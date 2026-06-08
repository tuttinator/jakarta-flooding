# Convenience targets — the notebooks are the source of truth, this is just glue.

BLOG_STATIC := ../caleb-tutty.com/static/data/jakarta-flooding
PROCESSED   := data/processed

.PHONY: help sync-blog notebooks fetch-boundaries fetch-waterways fetch-infrastructure preview clean

help:
	@echo "Targets:"
	@echo "  fetch-boundaries     — notebook 00 (DKI Jakarta boundary + kelurahan)"
	@echo "  fetch-waterways      — notebook 01 (OSM/HOTOSM waterways)"
	@echo "  fetch-infrastructure — notebook 02 (PetaBencana floodgates + pumps, OSM reservoirs)"
	@echo "  notebooks            — run notebooks 00..03 in order"
	@echo "  preview              — opens outputs/preview.png (static QGIS-style map)"
	@echo "  sync-blog            — rsync data/processed/ → caleb-tutty.com static dir"
	@echo "  clean                — remove generated raw downloads + processed JSON"

fetch-boundaries:
	uv run python notebooks/00_boundaries.py

fetch-waterways:
	uv run python notebooks/01_waterways.py

fetch-infrastructure:
	uv run python notebooks/02_infrastructure.py

notebooks:
	for nb in notebooks/0[0-9]_*.py; do echo "→ $$nb"; uv run python "$$nb" || exit 1; done

preview:
	open outputs/preview.png

sync-blog:
	mkdir -p $(BLOG_STATIC)
	rsync -av --delete $(PROCESSED)/ $(BLOG_STATIC)/
	@echo "Synced $(PROCESSED)/ → $(BLOG_STATIC)/"

clean:
	rm -rf data/raw/*
	rm -f $(PROCESSED)/*.json
