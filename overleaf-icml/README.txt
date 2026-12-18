ICML 2027 submission -- Overleaf project (anonymous)
=====================================================

THIS FOLDER IS GENERATED. Do not edit files here by hand: edit the sources
in paper-icml/ (and paper/generated/ through its generator), then rebuild
this folder and overleaf-icml.zip from the repository root with

    bash scripts/build_overleaf_bundle.sh

A test (tests/test_overleaf_bundle.py) fails when this folder no longer
equals a fresh build from the sources.

Overleaf settings (Menu -> Settings)
------------------------------------
  Compiler:       pdfLaTeX
  Main document:  main.tex
  TeX Live:       the reference PDF was compiled locally with TeX Live
                  2025 (pdfTeX). Choose TeX Live 2025 in Overleaf if it
                  is offered. A different TeX Live year can move line
                  breaks and so page counts; check that the main text
                  still ends before page 9 (8 pages) before submitting.

Upload: New Project -> Upload Project -> choose overleaf-icml.zip (or
upload the files of this folder, keeping the sections/, figures/ and
generated/ subfolders). Overleaf runs pdflatex, bibtex and the reruns
automatically (latexmk); no extra configuration is needed.

Recompiling locally, without any environment variables:

    pdflatex main
    bibtex main
    pdflatex main
    pdflatex main

(run pdflatex once more if the log still says "Rerun to get
cross-references right").

What is in here
---------------
  main.tex        anonymous main document (author block and artifact
                  wording are the anonymous form)
  appendix.tex    appendix, input at the end of main.tex
  sections/       body sections
  figures/        figure PDFs, TikZ figures and their data files
  generated/      number macros and tables written by the generator
  refs.bib        bibliography
  *.sty, *.bst    vendored ICML 2027 style files
