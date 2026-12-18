# Atlas Skill evaluation schema

## evals/evals.json

```json
{
  "skill_name": "example-skill",
  "evals": [
    {
      "id": 1,
      "prompt": "A realistic user task",
      "expected_output": "Expected deliverable and success conditions",
      "files": [],
      "assertions": [
        { "name": "output file exists", "type": "file_exists", "path": "report.md" }
      ]
    }
  ]
}
```

Supported assertion types:

- `response_contains`: `value`
- `response_regex`: `pattern` and optional `flags`
- `file_exists`: `path`
- `file_contains`: `path`, `value`
- `json_valid`: `path`

All file paths are resolved inside the individual run's `outputs/` directory. Path traversal is rejected.

## eval_metadata.json

Each test case receives an `eval_metadata.json` with `eval_id`, `eval_name`, `prompt` and `assertions`.

## grading.json

The grading result contains `expectations`. Every expectation uses exactly these fields:

- `text`: readable assertion label.
- `passed`: boolean.
- `evidence`: concise evidence or failure reason.

## timing.json

`total_tokens`, `duration_ms`, and `total_duration_seconds` are recorded for each run. Token counts are those reported or estimated by the Atlas run budget; they are not a provider billing statement.

## benchmark.json / benchmark.md

The benchmark compares `with_skill` and `without_skill`, with mean and population standard deviation for duration and token use. Pass rates are computed only from runs with objective assertions. Human review remains necessary for subjective quality.
