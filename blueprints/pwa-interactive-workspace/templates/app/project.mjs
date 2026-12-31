// ABS renders these values once. Keep the slug stable across releases.
export const project = Object.freeze({
  name: {{ project.name | json_value }},
  slug: {{ project.slug | json_value }},
  description: {{ project.description | json_value }},
  version: {{ project.version | json_value }},
});
