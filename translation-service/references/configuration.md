# Configuration

## Required environment variables

`DEEPLX_URL`

- Full translate endpoint such as `https://api.deeplx.org/<key>/translate`
- If not set, the skill tries to build the URL from `DEEPLX_API_KEY`

`SILICONFLOW_API_KEY`

- User-provided API key for SiliconFlow
- The skill never writes the key into repository files

## Optional environment variables

`DEEPLX_API_KEY`

- Used only when `DEEPLX_URL` is not provided

`DEEPLX_API_BASE`

- Default: `https://api.deeplx.org`

`SILICONFLOW_API_BASE`

- Default: `https://api.siliconflow.cn/v1`

`SILICONFLOW_MODEL`

- Default: `tencent/Hunyuan-MT-7B`

`GOOGLETRANS_DELAY`

- Default: `1.5`
- Increase this when Google starts rate limiting requests

`TRANSLATION_GLOSSARY`

- Optional custom glossary path
- Default: `assets/glossary.yaml`

## Notes

- Ask the user to export the variables before running scripts.
- If a required variable is missing, stop and request the key instead of guessing.
- Do not commit runtime keys into the skill folder.
