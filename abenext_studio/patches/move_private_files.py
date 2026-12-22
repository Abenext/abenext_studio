from abenext_studio.engine import storage
from abenext_studio.engine.publish import invalidate_live_cache


def execute():
	"""Publications and picture sizes move into private/files, which backups include."""
	if storage.move_old_files():
		invalidate_live_cache()
