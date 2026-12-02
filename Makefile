SHELL := /bin/bash
.PHONY: pdf overleaf

pdf:
	@mkdir -p entregas/build
	cd template && pdflatex -interaction=nonstopmode -halt-on-error -output-directory=../entregas/build Proposta.tex > ../entregas/build/pass-1.log
	cd entregas/build && BIBINPUTS=../../template: BSTINPUTS=../../template: bibtex Proposta > bibtex.log
	cd template && pdflatex -interaction=nonstopmode -halt-on-error -output-directory=../entregas/build Proposta.tex > ../entregas/build/pass-2.log
	cd template && pdflatex -interaction=nonstopmode -halt-on-error -output-directory=../entregas/build Proposta.tex > ../entregas/build/pass-3.log
	@! grep -E 'Overfull|There were undefined references|Citation .* undefined' entregas/build/Proposta.log
	cp entregas/build/Proposta.pdf relatorio.pdf

overleaf:
	@mkdir -p entregas
	@rm -f entregas/relatorio_3_overleaf.zip
	cd template && zip -qr ../entregas/relatorio_3_overleaf.zip . -i '*.tex' '*.bib' '*.bst' '*.pdf' '*.png' '*.ino' '*.yaml' '*.conf'
