# Stack note: Nginx

Detected by: `nginx.conf` at the top level, or a folder `nginx/`, `docker/nginx/`, `.docker/nginx/`,
`deploy/nginx/`.
A project skill or `.claude/rules/` file for this server comes first.

- Read first: the server block the task names and the includes it uses.
- Validate with `nginx -t` against a local copy or container; never reload a remote server in a task
  without the outbound gate and the user's go.
- Conventions: redirects (http to https, trailing slash, www) in one place; security headers set once;
  `try_files` for front controllers; caching headers per asset type.
- SEO overlap: canonical host and redirects must agree with the canonical URLs.
- Pitfalls: `if` inside `location`, duplicate `add_header` dropping inherited headers, logs with
  query strings that carry tokens.
