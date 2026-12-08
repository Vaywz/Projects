# Stack note: WordPress and WooCommerce

Detected by: `wp-config.php`, `wp-content/`, WordPress in `composer.json`; WooCommerce by
`wp-content/plugins/woocommerce/` or its package in `composer.json`.
A project skill or `.claude/rules/` file for this site comes first.

- Read first: the theme or plugin the task names (`style.css` / plugin header, `functions.php`,
  templates), never `wp-config.php` values.
- Conventions: change a child theme or a custom plugin, never core, a parent theme or a third-party
  plugin; hooks (`add_action`, `add_filter`) over edits; WooCommerce template overrides in the theme's
  `woocommerce/` folder.
- Security: escape output (`esc_html`, `esc_attr`, `esc_url`), sanitise input, nonces on forms and AJAX,
  capability checks (`current_user_can`), `$wpdb->prepare` for SQL.
- SEO: an SEO plugin may own titles, canonicals and sitemaps; configure it there.
- Database: options and post meta; schema changes through `dbDelta` in an activation hook.
- Pitfalls: editing a production site directly, plugin updates as part of a task, caching plugins hiding
  a change.
