# Outbound checklist

Judge every item against the destination and audience: a customer's name is fine in a mail to that
customer and a leak in a public repository.

## Leaks

**Credentials and keys.** API keys, tokens, passwords, private keys, connection strings, cloud
service-account files, `Authorization` headers in examples, cookies. Files that usually hold them:
`.env*`, `*.pem`, `*.key`, `id_rsa*`, `*.p12`, `.npmrc`, `.pypirc`, `.netrc`, `*.tfstate`, local
databases. In git also earlier unpushed commits, deleted files, notebook outputs, logs and fixtures.
Already pushed or sent: tell the user to revoke and rotate it first; cleaning history comes after.

**Personal data, anyone's.** Names with contact details, e-mail addresses, phone numbers, addresses,
ID or account numbers, health or financial details, photos. Git author and committer e-mails.
Customer records in fixtures, seed data, screenshots, logs or exports.

**Customer, company and third-party information.** Customer names and projects outside their own
correspondence, prices, contracts, roadmaps, incidents, people's performance, anything under NDA.
Content copied from someone else's private document or chat. Code we have no right to share.

**Internal environment.** Absolute paths with usernames (`/Users/[name]/`, `C:\Users\[name]\`), machine
names, internal hostnames, private IP ranges, VPN addresses, internal service ports, internal tool and
agent names. Links to private repositories, dashboards, Drive or wiki pages, localhost.

**Leftovers and metadata.** Office: author, company, comments, tracked changes (deleted text is still
inside), hidden text, speaker notes, hidden sheets, embedded files. PDF: author, annotations, attached
files, text under drawn-on "redactions". Images: EXIF (location), what is visible on screen. Strip at
the source and re-export (`exiftool -all= file` for images and PDFs; Word "Inspect Document"), then
gather evidence again.

**Repository hygiene.** Build output, dependencies, caches, `.DS_Store`, a `local_env.md`, a
`.local-state/` or `.quarantine/` folder left by an earlier version of this plugin, anything
machine-specific: none of it is sent. The plugin's own runtime state lives outside the repository and
needs no `.gitignore` entry; the project's `.gitignore` covers the rest.

## Reflects well on the sender

- **Tone:** nothing rude, sarcastic or blaming about people, customers, colleagues or other companies,
  including in code comments, commit messages and variable names.
- **Leftovers:** TODO, FIXME, TBD, lorem ipsum, `[insert name]`, `{{placeholder}}`, "DRAFT", notes to
  self, commented-out blocks, debug prints, test data.
- **Accuracy:** right names and spelling, right dates, numbers that add up, claims that can be backed,
  links that open for this reader, attachments the text mentions are attached.
- **Language and format:** typos and grammar; formatting that renders where it lands.
- **Drafting traces:** chat phrases ("Certainly!", "I hope this helps"), citation markers. Prose is
  handed to `humanizing-outbound-writing` in step 6.
- **Commits and PRs:** messages say what changed and why; no "wip" or "fix stuff" on a branch others
  read; no rants about earlier code.

## Per destination

| Destination | Extra checks |
|---|---|
| Public repository | permanent and scraped; author e-mails; whole history; licences |
| Private repository | who the collaborators are; forks; whether it may become public |
| E-mail | to/cc/bcc; reply-all needed?; quoted thread; final versions attached |
| Shared link or Drive | role (viewer/commenter/editor); "anyone with the link"; the folder's other content |
| Published page or artifact | anyone with the link can read it; what it loads and links |
| Chat channel | who is in it, including guests; history is searchable |

## Sources

Checked 2026-11-26.
- gitleaks (local secret scanner; `gitleaks git`, `gitleaks dir`): https://github.com/gitleaks/gitleaks
- GitHub push protection (server-side backstop for secrets only): https://docs.github.com/en/code-security/secret-scanning/introduction/about-push-protection
- Microsoft, inspecting documents for hidden data: https://support.microsoft.com/en-us/office/remove-hidden-data-and-personal-information-by-inspecting-documents-presentations-or-workbooks-356b7b5d-77af-44fe-a07f-9aa4d085966f
