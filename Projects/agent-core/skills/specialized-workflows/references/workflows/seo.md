---
name: seo
title: Technical SEO
summary: metadata, canonical URLs, indexability, sitemaps, structured data and multilingual consistency
triggers: seo, technical seo, meta title, meta description, metadata, canonical, canonical url, robots.txt, robots meta, noindex, indexability, indexing, sitemap, structured data, schema.org, json-ld, rich results, hreflang, open graph, og tags, twitter card, multilingual, translations
stacks: wordpress, react, vue-inertia, php-laravel, django, node
min_mode: standard
---

# Technical SEO

Use only the criteria the user's request needs. This playbook never adds scope.

## Trigger
A change to how pages are described to and indexed by search engines.

## Preconditions
- The pages or templates are named, and the languages when the site is multilingual.
- Who owns the metadata is known: templates, a framework head manager, or a CMS plugin (on WordPress
  an SEO plugin often does; configure it there instead of adding a second source).

## Tools
Read, Grep, Edit; the project's build or local server to read rendered HTML when the head is built at
runtime.

## Steps
1. Find where the head is produced for the named pages (template, layout, head component, plugin).
2. Title and description per page, unique, from the page's own content.
3. Canonical: absolute URL, one per page, self-referencing unless the request names another target;
   consistent with redirects and trailing-slash rules.
4. Indexability: robots meta and `robots.txt` allow what should be indexed; `noindex` only where
   intended; the sitemap lists indexable canonical URLs only.
5. Structured data (JSON-LD) only where relevant, of a schema.org type that matches the visible
   content, with no claims the page does not show.
6. Multilingual: `lang` attribute per language, reciprocal `hreflang` pairs plus `x-default`, a
   canonical per language version.

## Acceptance criteria (template)
- Metadata: [pages] have a unique title and description from their content.
- Canonical URLs: [pages] output one absolute canonical pointing to [target].
- Indexability: [pages] are indexable; [pages] are `noindex`; the sitemap lists only indexable
  canonical URLs.
- Structured data: [pages] output valid [type] JSON-LD matching the visible content.
- Multilingual consistency: [languages] have reciprocal hreflang, `x-default`, matching `lang` and
  per-language canonicals.
- Visible content unchanged unless requested.

## Verification
- Registered checks: the project's build; `git diff --stat`.
- The Judge reads the templates and, when the task saved it, the rendered HTML under the session's
  `artifacts/[ID]/`; it checks canonical, robots, hreflang and JSON-LD by reading them.

## Stop conditions
- Metadata is managed by a CMS plugin or a service outside the repository: report where to change it.
- A client-rendered app has no server-side head: report it as a finding; re-architecture is a
  separate request.

## Rollback
Git revert; a CMS plugin setting is restored by the user.
