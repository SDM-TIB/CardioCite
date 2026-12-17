.PHONY: check-release
check-release:
	python3 benchmark/check.py
	python3 benchmark/croissant.py --check
	python3 examples/euae049/example.py
	python3 construction/replay_split.py
	python3 construction/complexity/replay.py
	python3 provenance/check.py
	python3 retrieval/replay.py
	python3 retrieval/development/replay.py
	python3 evaluation/replay.py
	python3 evaluation/paper.py
