SHELL := /bin/bash
.PHONY: pdf overleaf

pdf:
	@mkdir -p build/latex
	cd docs && pdflatex -interaction=nonstopmode -halt-on-error -output-directory=../build/latex Proposta.tex > ../build/latex/pass-1.log
	cd build/latex && BIBINPUTS=../../docs: BSTINPUTS=../../docs: bibtex Proposta > bibtex.log
	cd docs && pdflatex -interaction=nonstopmode -halt-on-error -output-directory=../build/latex Proposta.tex > ../build/latex/pass-2.log
	cd docs && pdflatex -interaction=nonstopmode -halt-on-error -output-directory=../build/latex Proposta.tex > ../build/latex/pass-3.log
	@! grep -E 'Overfull|There were undefined references|There were undefined citations|Citation .* undefined' build/latex/Proposta.log
	cp build/latex/Proposta.pdf infraestrutura-monitoramento-temperatura-umidade.pdf

overleaf:
	@mkdir -p dist
	@rm -f dist/infraestrutura-monitoramento-overleaf.zip
	cd docs && zip -qr ../dist/infraestrutura-monitoramento-overleaf.zip . -i '*.tex' '*.bib' '*.bst' '*.pdf' '*.png' '*.ino' '*.yaml' '*.conf'
