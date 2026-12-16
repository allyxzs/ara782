.PHONY: build test demo grafico serve assets check clean

build:
	./bin/ara782 --version

test:
	python3 -m unittest discover -s tests -v

demo:
	./bin/ara782 demo

grafico:
	./bin/ara782 grafico assets/grafico.svg

serve:
	./bin/ara782 serve

assets:
	python3 tools/make_assets.py

check: test
	./bin/ara782 grafico /tmp/ara782-grafico-check.svg
	diff assets/grafico.svg /tmp/ara782-grafico-check.svg
	./bin/ara782 demo > /dev/null
	./bin/ara782 otimizar exemplo/consultas.sql > /dev/null

clean:
	find . -name __pycache__ -type d -exec rm -rf {} +
