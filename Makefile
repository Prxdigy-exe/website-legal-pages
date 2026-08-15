.PHONY: help check test lint fmt demo clean install evals vendors setup-repo

help:
	@echo "make test     run the test suite (no network)"
	@echo "make lint     ruff check"
	@echo "make fmt      ruff format"
	@echo "make check    lint + test  (run this before opening a PR)"
	@echo "make demo     scan the bundled example fixture end to end"
	@echo "make evals    behavioural evals for the skill (needs claude CLI, costs money)"
	@echo "make vendors  validate data/vendors.json"
	@echo "make install  symlink this checkout into ~/.claude/skills"

test:
	python3 -m pytest tests

lint:
	python3 -m ruff check scripts tests

fmt:
	python3 -m ruff format scripts tests

check: lint vendors test

vendors:
	@python3 -c "import sys; sys.path.insert(0,'scripts'); import scan_site as s; \
	v,w=s.load_vendors(); print(f'{len(v)} vendor signatures valid'); \
	[print('warning:',x) for x in w]"

evals:
	python3 evals/run_evals.py --out evals/results/latest.json

demo:
	@mkdir -p .demo
	python3 scripts/scan_site.py --dir examples/broken-site --audit --out .demo/scan.json
	python3 scripts/build_pages.py --audit .demo/scan.json --out .demo/report.html
	@echo "\nOpen .demo/report.html"

install:
	@mkdir -p ~/.claude/skills
	@ln -sfn "$(CURDIR)" ~/.claude/skills/website-legal-pages
	@echo "linked $(CURDIR) -> ~/.claude/skills/website-legal-pages"

clean:
	rm -rf .demo .pytest_cache .ruff_cache **/__pycache__
