"""The sandboxed Jinja environment component templates run in (architecture §7.3, §18.3).

Templates get autoescaping, a sandbox that blocks access to internals, and only the helpers the
renderer passes in. They can't include, import or extend other templates, so a component can only
render what its own folder contains.
"""

from jinja2 import nodes
from jinja2.sandbox import ImmutableSandboxedEnvironment

FORBIDDEN_NODES = (nodes.Extends, nodes.Include, nodes.Import, nodes.FromImport)

_env = None


def get_env() -> ImmutableSandboxedEnvironment:
	global _env
	if _env is None:
		_env = ImmutableSandboxedEnvironment(autoescape=True, trim_blocks=True, lstrip_blocks=True)
	return _env


def check_template(source: str, name: str) -> list[str]:
	"""Return problems with a component template (syntax errors, forbidden tags)."""
	env = get_env()
	try:
		tree = env.parse(source, name=name)
	except Exception as e:  # jinja2.TemplateSyntaxError and friends
		line = getattr(e, "lineno", None)
		return [f"template.html has a syntax error{f' on line {line}' if line else ''}: {e}"]
	errors = []
	for kind in FORBIDDEN_NODES:
		for node in tree.find_all(kind):
			errors.append(
				f"template.html line {node.lineno}: '{kind.__name__.lower()}' isn't allowed; a component renders only its own template."
			)
	return errors


def compile_template(source: str, name: str):
	return get_env().from_string(source)
