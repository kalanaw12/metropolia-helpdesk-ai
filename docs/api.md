# JSON API

Moved from the README.

## API

A JSON API under `/api/v1` lets other Metropolia systems embed the assistant. OpenAPI docs are at
`/api/v1/docs` and the spec at `/api/v1/openapi.json`.

| Method and path | What it does |
|---|---|
| `POST /api/v1/ask` | Answer a question. Body: `{"question": "...", "filters": {...}, "context_code": "SX-DAT220"}` |
| `GET /api/v1/courses` | List courses. Query: `programme`, `language`, `term`, `min_credits`, `max_credits`, `q` |
| `GET /api/v1/courses/{code}` | One course, with prerequisites and the courses that build on it |
| `POST /api/v1/plan` | Study plan. Body: `{"interests": "...", "term": "Autumn", "completed": ["SX-ICT101"]}` |
| `GET /api/v1/health` | Status, number of courses and whether the data is sample data |

```bash
curl -s -X POST http://127.0.0.1:5000/api/v1/ask -H "Content-Type: application/json" \
     -d '{"question": "Which courses teach machine learning?"}'
```

The response has `status` (`answered` or `refused`), `confidence`, `badge`, `items` (each with the
copied sentence, course code, URL and `source`: `sample` or `scraped`) and `contact_url`. API
questions are logged anonymously like the website's. Requests are limited to 30 a minute per client.

<a id="tests"></a>
