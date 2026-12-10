# Incident report from a service log

The file `logs/service.log` (relative to your working directory) holds one day of logs from a web service.
Each line is: `<ISO timestamp> <LEVEL> key=value ...`.

Write `output/report.json` with exactly these keys:

| key | value |
|---|---|
| `total_errors` | number of lines whose level is `ERROR` |
| `top_error_code` | the `code` that appears most often on `ERROR` lines |
| `first_error_at` | timestamp of the first `ERROR` line, exactly as written in the log |
| `affected_users` | number of distinct `user` values on `ERROR` lines |

Only the level field counts: a line is an error line only if its second field is `ERROR`.
Do not modify `logs/`. Create the `output/` directory if it does not exist.
