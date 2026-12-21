#!/usr/bin/env python3
"""Write PreFACE_TGCN.tex as ONE self-contained file for the TGCN portal.

It copies in the preamble, the results macros (results/*.tex), the paper
body and, once it exists, the reference list (PreFACE_TGCN.bbl). References
to the supplementary (\\ref{S-...}) become the numbers read from
PreFACE_TGCN_supplementary.aux. Called by build.sh; do not edit the output.

    python3 flatten_tgcn.py            # inline the .bbl if present
    python3 flatten_tgcn.py --no-bib   # keep \\bibliography{ref} (build passes)
"""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def read(p):
    with open(p) as f:
        return f.read()


def strip_comments(src):
    """Drop TeX comments. A comment-only line is removed; an inline comment
    keeps its '%' so the end of the line is still ignored, as before."""
    out = []
    for line in src.split('\n'):
        k = None
        for m in re.finditer('%', line):
            j = m.start(); bs = 0
            while j - 1 - bs >= 0 and line[j - 1 - bs] == '\\':
                bs += 1
            if bs % 2 == 0:
                k = m.start(); break
        if k is None:
            out.append(line)
        elif line[:k].strip() == '':
            continue
        else:
            out.append(line[:k + 1])
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(out))


def strip_hdr(s):
    return s.replace('% Generated from PreFACE.tex for the IEEE TGCN submission.\n', '', 1)


def main():
    os.chdir(HERE)
    no_bib = '--no-bib' in sys.argv
    # preamble with every results file copied in
    pre = strip_hdr(read('preface_tgcn_preamble.tex'))
    def inline_input(m):
        name = m.group(1)
        path = name if name.endswith('.tex') else name + '.tex'
        body = read(path).rstrip('\n')
        return ('%% ---- begin %s ----\n%s\n%% ---- end %s ----' % (path, body, path))
    pre = re.sub(r'\\input\{(results/[^}]+)\}', lambda m: inline_input(m), pre)
    _g = re.search(r'\\makeatletter\n\\newcommand\{\\prefaceAssertFresh\}.*?\\makeatother\n', pre, flags=re.S)
    assert _g, 'freshness guard block not found'
    pre = pre[:_g.start()] + pre[_g.end():]
    assert '\\input{' not in pre, 'unexpected \\input left in the preamble'

    body = strip_hdr(read('PreFACE_TGCN_body.tex'))
    assert '\\input{' not in body, 'unexpected \\input in the body'

    # supplementary numbers
    supp = {}
    if os.path.exists('PreFACE_TGCN_supplementary.aux'):
        for m in re.finditer(r'\\newlabel\{([^}]+)\}\{\{(.*?)\}\{', read('PreFACE_TGCN_supplementary.aux')):
            val = m.group(2)
            val = re.sub(r'^\\mbox\s*\{(.*)\}$', r'\1', val)
            supp[m.group(1)] = val
    missing = []
    def sref(m):
        lab = m.group(1)
        if lab in supp:
            return supp[lab]
        missing.append(lab)
        return m.group(0)
    body = re.sub(r'\\ref\{S-([^}]+)\}', sref, body)
    assert '{S-' not in re.sub(r'\\ref\{S-[^}]+\}', '', body), 'S- label in a form other than \\ref'

    # reference list
    bib_inlined = False
    if not no_bib and os.path.exists('PreFACE_TGCN.bbl'):
        bbl = read('PreFACE_TGCN.bbl').rstrip('\n')
        assert body.count('\\bibliography{ref}') == 1
        body = body.replace('\\bibliography{ref}', bbl)
        bib_inlined = True

    xr = ''
    if missing:  # first build from scratch: let xr resolve them this pass
        xr = ('\\usepackage{xr}\n'
              '\\externaldocument[S-]{PreFACE_TGCN_supplementary}\n')

    out = ('\\pdfminorversion=7\n'
           '\\documentclass[journal,12pt,draftclsnofoot,onecolumn]{IEEEtran}\n'
           + pre.rstrip('\n') + '\n' + xr +
           '\\begin{document}\n' + body.rstrip('\n') + '\n\\end{document}\n')
    out = strip_comments(out)
    with open('PreFACE_TGCN.tex', 'w') as f:
        f.write(out)
    print('PreFACE_TGCN.tex: single file; %d supplementary refs fixed, %d left to xr; '
          'bibliography %s' % (len(re.findall(r'\\ref\{S-', read('PreFACE_TGCN_body.tex'))) - len(missing),
                               len(missing), 'inlined' if bib_inlined else 'from ref.bib'))


if __name__ == '__main__':
    main()
