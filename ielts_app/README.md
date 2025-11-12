# IELTS Speaking Practice Generator

This command-line utility creates IELTS speaking practice materials from a
question, an answer, and a set of useful expressions. The tool produces a
JSON file with the structured conversation and a short MP4 video that
highlights the useful expressions.

## Usage

```bash
python app.py \
  --question "Do you prefer to study alone or with others?" \
  --answer "I usually study alone because it helps me stay focused..." \
  --expressions "stay focused" "carve out some time" \
  --output-dir my_practice
```

Arguments:

- `--question`: The IELTS speaking question.
- `--answer`: Your sample answer to the question.
- `--expressions`: Optional list of high-scoring expressions. You can pass
  multiple flags or supply a single semicolon-separated string.
- `--output-dir`: Directory that will contain the generated files. Defaults to
  `ielts_output`.
- `--video-name`: Optional custom filename for the MP4 video (defaults to
  `ielts_speaking_practice.mp4`).
- `--conversation-name`: Optional custom filename for the JSON conversation
  file (defaults to `conversation.json`).

The generated video contains four slides:

1. Introductory instructions
2. The IELTS question
3. The answer with highlighted expressions
4. A recap of the useful expressions

Useful expressions are highlighted with a yellow background in the answer
slide and listed in red on the final slide.
