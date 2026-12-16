# Failure Modes

## DeepLX

- Missing key or URL -> configuration error
- Public node instability -> HTTP 4xx/5xx
- Good for plain text, weak for YAML and strict Markdown metadata

## GoogleTrans

- IP restriction -> `429` or transport errors
- Dependency mismatch -> `httpcore` / `httpx` runtime errors
- Use as Markdown/YAML primary channel only when health check passes

## SiliconFlow

- Missing API key -> configuration error
- Slower than DeepLX
- Can paraphrase more than desired
- Can destroy frontmatter if used without placeholders

## Batch guidance

- Do not run `split_channels` if exact output style consistency matters across all files.
- Retry failed files with the opposite channel, not the same channel.
- Keep per-file logs so the user can identify which channel produced each output.
