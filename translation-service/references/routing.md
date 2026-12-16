# Routing Rules

## Default routing

- `plain_text` -> primary `deeplx`, fallback `siliconflow`
- `markdown` -> primary `googletrans`, fallback `siliconflow`
- `yaml` -> primary `googletrans`, fallback `siliconflow`
- `txt` / `html` / `doc` / `docx` / `pdf` extracted text -> primary `siliconflow`, fallback `googletrans`

## Why

- `deeplx` is the fastest channel for normal text, but it breaks YAML keys and can disturb strict structure
- `googletrans` is the best fit for Markdown and YAML when structure protection works, but it is unstable and may fail on restricted IPs
- `siliconflow` is slower, but it is the most useful fallback for long extracted document text and the safest non-Google option when accuracy matters more than speed

## Dispatch modes

`primary_then_fallback`

- Translate each file with the primary channel
- Retry only failed files with the fallback channel

`split_channels`

- Assign alternating files in the same route group to the two available channels
- Retry failed files with the opposite channel at the end

Use `split_channels` only when throughput matters more than perfectly consistent style
