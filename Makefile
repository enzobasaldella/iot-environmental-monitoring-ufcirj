SHELL := /bin/bash
.PHONY: pdf pacote

pdf:
	@mkdir -p compilacao/latex
	cd documentacao && pdflatex -interaction=nonstopmode -halt-on-error -output-directory=../compilacao/latex Proposta.tex > ../compilacao/latex/pass-1.log
	cd compilacao/latex && BIBINPUTS=../../documentacao: BSTINPUTS=../../documentacao: bibtex Proposta > bibtex.log
	cd documentacao && pdflatex -interaction=nonstopmode -halt-on-error -output-directory=../compilacao/latex Proposta.tex > ../compilacao/latex/pass-2.log
	cd documentacao && pdflatex -interaction=nonstopmode -halt-on-error -output-directory=../compilacao/latex Proposta.tex > ../compilacao/latex/pass-3.log
	@! grep -E 'Overfull|There were undefined references|There were undefined citations|Citation .* undefined' compilacao/latex/Proposta.log
	cp compilacao/latex/Proposta.pdf infraestrutura-monitoramento-temperatura-umidade.pdf

pacote: pdf
	@mkdir -p distribuicao
	@rm -f distribuicao/artigo-overleaf.zip
	cd documentacao && zip -qr -9 ../distribuicao/artigo-overleaf.zip . -i '*.tex' '*.bib' '*.bst' '*.pdf' '*.png' '*.ino' '*.yaml' '*.conf'
	zip -q -9 distribuicao/artigo-overleaf.zip infraestrutura-monitoramento-temperatura-umidade.pdf
