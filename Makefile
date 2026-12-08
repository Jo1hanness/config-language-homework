.PHONY: test examples

test:
	PYTHONPATH=src python3 -m unittest discover -s tests -v

examples:
	./run.sh < examples/server.conf
	./run.sh < examples/course.conf
