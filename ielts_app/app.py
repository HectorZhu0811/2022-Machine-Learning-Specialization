#!/usr/bin/env python3
"""IELTS Speaking practice content generator.

This module provides a command-line tool that takes an IELTS speaking
question and answer together with a list of useful expressions.  It
creates:

* A conversation text file that lists the question, answer, and
  highlighted expressions in a structured format.
* A short MP4 video that presents the question, the answer (with the
  highlighted expressions visually emphasized), and a closing slide
  that lists the expressions.

The implementation avoids any external APIs so that it can run fully
offline.  The video rendering uses Pillow for drawing the slides and
MoviePy to assemble the final clip.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont

DEFAULT_VIDEO_FILENAME = "ielts_speaking_practice.mp4"
DEFAULT_CONVERSATION_FILENAME = "conversation.json"

BACKGROUND_COLOR = (248, 249, 250)
CARD_COLOR = (255, 255, 255)
PRIMARY_COLOR = (21, 101, 192)
TEXT_COLOR = (33, 37, 41)
HIGHLIGHT_BG = (255, 235, 156)
HIGHLIGHT_TEXT = (33, 37, 41)
EXPRESSION_COLOR = (220, 53, 69)

VIDEO_SIZE = (1280, 720)
MARGIN = 80
TITLE_FONT_SIZE = 64
BODY_FONT_SIZE = 40
LINE_SPACING = 12


class Conversation:
    """Structured representation of an IELTS speaking conversation."""

    def __init__(self, question: str, answer: str, expressions: Sequence[str]):
        self.question = question.strip()
        self.answer = answer.strip()
        self.expressions = [expr.strip() for expr in expressions if expr.strip()]

    def to_dict(self) -> dict:
        return {
            "question": self.question,
            "answer": self.answer,
            "useful_expressions": self.expressions,
        }

    def to_text(self) -> str:
        parts = [
            "IELTS Speaking Practice",
            "========================",
            "",
            "Question:",
            self.question,
            "",
            "Answer:",
            self.answer,
        ]
        if self.expressions:
            parts.extend(["", "Useful expressions:"])
            for expr in self.expressions:
                parts.append(f"- {expr}")
        return "\n".join(parts)


def load_font(size: int) -> ImageFont.FreeTypeFont:
    """Load a TrueType font that is likely to exist in the environment."""

    preferred_fonts = [
        "DejaVuSans.ttf",
        "Arial.ttf",
        "LiberationSans-Regular.ttf",
    ]
    for font_name in preferred_fonts:
        try:
            return ImageFont.truetype(font_name, size)
        except OSError:
            continue
    # Fallback to the default bitmap font if none of the TTF fonts is found.
    return ImageFont.load_default()


def save_conversation(conversation: Conversation, output_path: Path) -> None:
    output_path.write_text(json.dumps(conversation.to_dict(), indent=2, ensure_ascii=False),
                           encoding="utf-8")


def tokenize_with_highlight(text: str, expressions: Sequence[str]) -> List[dict]:
    """Tokenize text and mark which tokens belong to highlighted expressions."""

    mask = [False] * len(text)
    lowered = text.lower()
    for expr in expressions:
        expr_clean = expr.strip()
        if not expr_clean:
            continue
        expr_lower = expr_clean.lower()
        start = 0
        while True:
            idx = lowered.find(expr_lower, start)
            if idx == -1:
                break
            end = idx + len(expr_lower)
            for i in range(idx, end):
                mask[i] = True
            start = end

    tokens: List[dict] = []
    position = 0
    while position < len(text):
        if text[position] == "\n":
            tokens.append({"text": "\n", "highlight": False})
            position += 1
            continue
        # Match whitespace or non-whitespace sequences
        if text[position].isspace():
            end = position
            while end < len(text) and text[end].isspace() and text[end] != "\n":
                end += 1
        else:
            end = position
            while end < len(text) and not text[end].isspace():
                end += 1
        token_text = text[position:end]
        highlight = any(mask[position:end])
        tokens.append({"text": token_text, "highlight": highlight})
        position = end
    return tokens


def wrap_tokens(tokens: Sequence[dict], draw: ImageDraw.ImageDraw, font: ImageFont.FreeTypeFont,
                max_width: int) -> List[List[dict]]:
    """Wrap tokens into lines that fit into max_width."""

    lines: List[List[dict]] = []
    current_line: List[dict] = []
    current_width = 0

    def flush_line():
        nonlocal current_line, current_width
        if current_line:
            lines.append(current_line)
            current_line = []
            current_width = 0

    for token in tokens:
        text = token["text"]
        if text == "\n":
            flush_line()
            continue
        token_width = draw.textlength(text, font=font)
        if not current_line and text.isspace():
            # Skip leading spaces on a new line.
            continue
        if current_line and current_width + token_width > max_width and not text.isspace():
            flush_line()
        if not current_line and text.isspace():
            continue
        current_line.append(token)
        current_width += token_width
        if text.isspace() and current_width > max_width:
            flush_line()
    flush_line()
    return lines


def draw_text_with_highlights(draw: ImageDraw.ImageDraw, text: str, expressions: Sequence[str],
                              font: ImageFont.FreeTypeFont, start_y: int, max_width: int) -> int:
    """Draw text with highlighted expressions, returning the final y coordinate."""

    tokens = tokenize_with_highlight(text, expressions)
    lines = wrap_tokens(tokens, draw, font, max_width)
    _, _, _, font_height = font.getbbox("Ag")
    line_height = font_height + LINE_SPACING
    y = start_y
    for line in lines:
        x = MARGIN
        for token in line:
            segment = token["text"]
            if not segment:
                continue
            width = draw.textlength(segment, font=font)
            if token["highlight"] and segment.strip():
                draw.rectangle((x, y, x + width, y + font_height), fill=HIGHLIGHT_BG)
                draw.text((x, y), segment, font=font, fill=HIGHLIGHT_TEXT)
            else:
                draw.text((x, y), segment, font=font, fill=TEXT_COLOR)
            x += width
        y += line_height
    return y


def render_slide(title: str, body: str, expressions: Sequence[str]) -> Image.Image:
    """Render a slide image that contains the provided text."""

    image = Image.new("RGB", VIDEO_SIZE, BACKGROUND_COLOR)
    draw = ImageDraw.Draw(image)

    # Draw card background
    card_left = MARGIN // 2
    card_top = MARGIN // 2
    card_right = VIDEO_SIZE[0] - MARGIN // 2
    card_bottom = VIDEO_SIZE[1] - MARGIN // 2
    draw.rounded_rectangle((card_left, card_top, card_right, card_bottom), radius=30,
                           fill=CARD_COLOR)

    title_font = load_font(TITLE_FONT_SIZE)
    body_font = load_font(BODY_FONT_SIZE)

    draw.text((MARGIN, MARGIN), title, font=title_font, fill=PRIMARY_COLOR)
    _, _, _, title_height = title_font.getbbox(title or "Ag")
    body_start_y = MARGIN + title_height + 30

    draw_text_with_highlights(draw, body, expressions, body_font, body_start_y,
                              VIDEO_SIZE[0] - 2 * MARGIN)
    return image


def render_expressions_slide(expressions: Sequence[str]) -> Image.Image:
    image = Image.new("RGB", VIDEO_SIZE, BACKGROUND_COLOR)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((MARGIN // 2, MARGIN // 2,
                            VIDEO_SIZE[0] - MARGIN // 2,
                            VIDEO_SIZE[1] - MARGIN // 2),
                           radius=30, fill=CARD_COLOR)
    title_font = load_font(TITLE_FONT_SIZE)
    body_font = load_font(BODY_FONT_SIZE)

    draw.text((MARGIN, MARGIN), "Useful Expressions", font=title_font, fill=PRIMARY_COLOR)
    _, _, _, title_height = title_font.getbbox("Useful Expressions")
    y = MARGIN + title_height + 20

    if not expressions:
        draw.text((MARGIN, y), "No expressions provided.", font=body_font, fill=TEXT_COLOR)
        return image

    for expr in expressions:
        draw.text((MARGIN, y), f"• {expr}", font=body_font, fill=EXPRESSION_COLOR)
        _, _, _, font_height = body_font.getbbox(expr or "Ag")
        y += font_height + LINE_SPACING
    return image


def create_video(conversation: Conversation, output_path: Path) -> None:
    """Create the IELTS speaking practice video."""

    try:
        from moviepy.editor import ImageClip, concatenate_videoclips
    except ImportError as exc:  # pragma: no cover - user guidance path
        raise RuntimeError(
            "moviepy is required to render the practice video. Install it with 'pip install moviepy'."
        ) from exc

    slides: List[Tuple[Image.Image, float]] = []
    intro_text = "Practice this IELTS Speaking response. Pay attention to the highlighted expressions."
    slides.append((render_slide("IELTS Speaking Practice", intro_text, []), 3.5))
    slides.append((render_slide("Question", conversation.question, []), 5.0))
    slides.append((render_slide("Answer", conversation.answer, conversation.expressions), 8.0))
    slides.append((render_expressions_slide(conversation.expressions), 5.0))

    clips = []
    for image, duration in slides:
        clip = ImageClip(np.array(image)).set_duration(duration)
        clips.append(clip)
    video = concatenate_videoclips(clips, method="compose")
    video.write_videofile(str(output_path), fps=24)


def parse_expressions(raw: Iterable[str]) -> List[str]:
    expressions: List[str] = []
    for item in raw:
        if not item:
            continue
        expressions.extend([part.strip() for part in item.split(";") if part.strip()])
    return expressions


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate IELTS speaking practice assets.")
    parser.add_argument("--question", required=True, help="IELTS speaking question text")
    parser.add_argument("--answer", required=True, help="Proposed answer text")
    parser.add_argument(
        "--expressions",
        nargs="*",
        default=[],
        help="List of useful expressions. You can pass multiple arguments or a semicolon-separated string.",
    )
    parser.add_argument(
        "--output-dir",
        default="ielts_output",
        help="Directory where the conversation and video files will be stored.",
    )
    parser.add_argument(
        "--video-name",
        default=DEFAULT_VIDEO_FILENAME,
        help="Filename for the generated MP4 video.",
    )
    parser.add_argument(
        "--conversation-name",
        default=DEFAULT_CONVERSATION_FILENAME,
        help="Filename for the generated conversation JSON file.",
    )
    return parser


def main(args: Sequence[str] | None = None) -> None:
    parser = build_parser()
    parsed = parser.parse_args(args=args)
    expressions = parse_expressions(parsed.expressions)
    conversation = Conversation(parsed.question, parsed.answer, expressions)

    output_dir = Path(parsed.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    conversation_path = output_dir / parsed.conversation_name
    video_path = output_dir / parsed.video_name

    save_conversation(conversation, conversation_path)
    create_video(conversation, video_path)

    print(f"Conversation saved to: {conversation_path}")
    print(f"Video saved to: {video_path}")


if __name__ == "__main__":
    main()
