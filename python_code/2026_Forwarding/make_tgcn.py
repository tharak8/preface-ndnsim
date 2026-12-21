#!/usr/bin/env python3
"""Split PreFACE.tex into a self-contained TGCN submission folder.

Reads PreFACE.tex (never writes it). Writes TGCN/:
  preface_tgcn_preamble.tex   shared preamble
  PreFACE_TGCN_body.tex       main paper body
  PreFACE_TGCN.tex            single-column, double-spaced, 12 pt (review format)
  PreFACE_TGCN_double_column.tex  two-column IEEE journal format, same body
  PreFACE_TGCN_supplementary.tex  supplementary material
"""
import re, sys, os, shutil

SRC = sys.argv[1]
OUT = sys.argv[2]
src = open(SRC).read()

pre_start = src.index('\\usepackage{amsmath')
doc_start = src.index('\\begin{document}') + len('\\begin{document}\n')
doc_end = src.index('\\end{document}')
preamble = src[pre_start:src.index('\\begin{document}')]
body = src[doc_start:doc_end]

supp = {k: [] for k in ['notation', 'figs', 'proofs4', 'deriv', 'proofs',
                         'retention', 'fresh', 'results']}


def cut(start, end, dest, replacement='', end_inclusive=True, occurrence_after=None):
    """Move body[start ... end] to supp[dest]; put replacement in its place."""
    global body
    assert body.count(start) == 1, ('start not unique', start[:70], body.count(start))
    i = body.index(start)
    j = body.index(end, i)
    if end_inclusive:
        j += len(end)
    block = body[i:j]
    if dest:
        supp[dest].append(block)
    body = body[:i] + replacement + body[j:]
    return block


def rep(a, b):
    global body
    assert body.count(a) == 1, ('rep not unique', a[:70], body.count(a))
    body = body.replace(a, b)


# ---- Section II: the pipeline figure stays in the main paper; inline its
# TikZ source so the uploaded file needs no \input.
rep('\\resizebox{\\prefacefigwidth}{!}{\\input{fig_pipeline.tex}}',
    '\\resizebox{\\prefacefigwidth}{!}{%\n' + open(os.path.join(os.path.dirname(os.path.abspath(SRC)), 'fig_pipeline.tex')).read().rstrip('\n') + '}')
# ---- Section III: notation table (the timeline figure stays in the main paper)
cut('\\begin{table}[!tp]\n\\caption{Notation.}', '\\end{table}\n', 'notation')
# ---- Section IV
cut('\\textit{Proof}: In a slot, each consumer does exactly one', 'slots. \\qed\n', 'proofs4',
    replacement='\\textit{Proof sketch}: Each consumer independently requests one item\n'
    '$n\\notin\\CS$, with probability $\\gamma q_n$, or adds nothing to the PIT,\n'
    'so the counts are multinomial with $K$ trials, and the consumers choose\n'
    'afresh in every slot. The full proof is in\n'
    'Section~\\ref{sapp:proofs4} of the supplementary material. \\qed\n')
cut('\\begin{figure*}[t]\n\\centering\n\\prefacefit{%\n\\begin{tikzpicture}[>={Stealth[length=2mm]},font=\\small,',
    '\\label{fig:mdp-example}\n\\end{figure*}\n', 'figs')
cut('\\textit{Proof}: Let $n\\in\\CS^t$. Under $a^t=n$', 'times the expected number of such probes. \\qed\n',
    'proofs4',
    replacement='\\textit{Proof sketch}: A probe to $n\\in\\CS^t$ leads to the same\n'
    'distribution of next states as waiting and, by~\\eqref{eq:reward}, earns\n'
    '$\\lambda e_{\\mathrm{p}}$ less, so replacing it by $\\emptyset$ never lowers\n'
    'the total reward. The full proof is in Section~\\ref{sapp:proofs4} of the\n'
    'supplementary material. \\qed\n')
cut('\\begin{algorithm}[!t]\n\\caption{Bisection', '\\end{algorithm}\n', 'proofs4')
cut('\\subsection{From PreFACE\'s MDP Back to FRESH}',
    '%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%\n\\section{PreFACE: Overview',
    'proofs4', end_inclusive=False)
# ---- Section VI-A: the written-out Bellman equation and Steps 1-3
cut('The bracket in~\\eqref{eq:bellman-joint} is an expectation over the',
    '\\par \\emph{Two simplifications.}', 'deriv', end_inclusive=False,
    replacement='By Proposition~\\ref{prop:reduced}, a probe to an item in the CS\n'
    'never attains the maximum in~\\eqref{eq:bellman-joint} when $\\lambda>0$, so\n'
    'the maximum can be taken over $a^t\\in\\{\\emptyset\\}\\cup(\\Prod\\setminus\\CS^t)$.\n'
    'Section~\\ref{sapp:deriv} of the supplementary material writes\n'
    '\\eqref{eq:bellman-joint} out over every action and outcome, and checks\n'
    'that the probabilities of each action add up to $1$.\n\n')
cut('\\par \\emph{From~\\eqref{eq:bellman-joint} to the per-item equation.}',
    '\\begin{theorem}[Threshold over the request set]', 'deriv', end_inclusive=False,
    replacement=r'''\par \emph{The per-item equation.} Let $m_n$ be the number of unanswered
probes to $n$ so far in the period. The belief starts the period at
$w_n$, the probability that producer $n$ is awake
(Section~\ref{sec:duty-fresh}), and falls by~\eqref{eq:belief} after
each unanswered probe, so $b_n^t=\beta_n(m_n)$ depends on $w_n$,
$\ell_n$ and $m_n$ alone. Under (S1)--(S2), a probe to $n\notin\CS^t$ is
answered with probability $b_n^t\ell_n$, earns $d_nT_R^t-\lambda
e_{\mathrm{p}}$ and ends the item's MDP, as $n$ enters the CS; otherwise
it earns $-\lambda e_{\mathrm{p}}$ and moves the item to $m_n+1$. Its
expected reward is
\begin{equation}\label{eq:index}
\Delta(n,t)=d_n\,b_n^t\,\ell_n\,T_R^t-\lambda e_{\mathrm{p}},
\end{equation}
the freshness a reply to $n$ delivers at demand rate $d_n$, less the
priced energy of the probe: the stage reward~\eqref{eq:reward} of
probing $n$ less that of waiting, with $\PIT_n^t$ replaced by $d_n$. The
value of~\eqref{eq:bellman-joint} is then
$V_t(\mathbf{s}^t)=\sum_{n\notin\CS^t}V_t^n(m_n)$, the sum of the values
of per-item MDPs, with $V_{T_D}^n\equiv0$ and
\begin{align}
V_t^n(m)&=\max\Big\{\underbrace{V_{t+1}^n(m)}_{\text{wait}},\notag\\
&\qquad\underbrace{\Delta(n,t)+(1-b_n^t\ell_n)\,V_{t+1}^n(m+1)}_{\text{probe}}\Big\},\label{eq:bellman}
\end{align}
\end{subequations}
where $m=m_n$ and $b_n^t=\beta_n(m)$; a cached item is never probed and
adds $0$. \textit{Proof sketch}: under (S1) each probe moves only its own
item, and under (S2) no reward depends on the PIT counts, so the
expectation in~\eqref{eq:bellman-joint} splits item by item and its
maximum is the sum of the per-item maxima, by backward induction from
$T_D$. Section~\ref{sapp:deriv} of the supplementary material gives the
full derivation. Since (S2) credits a reply at $d_n$ alone, $V_t^n$
undervalues the item (Remark~\ref{rem:myopic}).

''')
rep('Appendix~\\ref{app:proof} gives the full proof. \\qed',
    'Section~\\ref{app:proof} of the supplementary material gives the full\nproof. \\qed')
cut('\\textit{Proof}: Under (S1), each item runs its own MDP, and its belief and',
    'and taking expectations gives the claim. \\qed\n', 'proofs',
    replacement='\\textit{Proof sketch}: Under (S1) the items run independently.\n'
    'Coupling the runs at two prices, the right side of~\\eqref{eq:threshold}\n'
    'rises with $\\lambda$ and a stopped item never resumes\n'
    '(Theorem~\\ref{thm:decomp}), so no run of probes lasts longer at the\n'
    'higher price. The full proof is in Section~\\ref{sapp:proofs} of the\n'
    'supplementary material. \\qed\n')
# ---- Section VII
cut('\\begin{figure}[t]\n\\centering\n{\\resizebox{0.98\\prefacefigwidth}',
    '\\label{fig:retchain}\n\\end{figure}\n', 'retention')
cut('\\textit{Proof}: Equal residuals make', 'and the chain exact. \\qed\n', 'proofs',
    replacement='\\textit{Proof sketch}: Equal residuals make~\\eqref{eq:lu} a fixed\n'
    'ranking, so $n$ is resident exactly when it has been fetched and is not\n'
    'blocked, and blocking never ends within a period. The full proof is in\n'
    'Section~\\ref{sapp:proofs} of the supplementary material. \\qed\n')
cut('\\subsection{A Retention Chain}', '\\subsection{The Complete Policy}', 'retention',
    end_inclusive=False)
# ---- Section VIII
cut('\\textit{Proof}: (a)~After a period\'s first success',
    'margin, so once the estimates are close enough no decision changes. \\qed\n', 'proofs',
    replacement='\\textit{Proof sketch}: (a) and (c) follow from the strong law of\n'
    'large numbers, (b) from Kolmogorov\'s strong law over the probed periods\n'
    'together with (a), and (d) from the continuity of~\\eqref{eq:threshold}\n'
    'and~\\eqref{eq:belief} in the parameters. The full proof is in\n'
    'Section~\\ref{sapp:proofs} of the supplementary material. \\qed\n')
# ---- Section IX
cut('\\begin{table}[t]\n\\caption{Nominal simulation parameters.}', '\\end{table}\n', 'results')
rep('\\par Table~\\ref{tab:params} lists the nominal configuration.',
    '\\par The nominal configuration (Table~\\ref{tab:params} of the\n'
    'supplementary material) has $N=50$ producers, $K=200$ consumers,\n'
    '$\\gamma=0.05$, $z=0.8$, $T_D=40$ slots, a CS of $\\cH=10$ items, a\n'
    'budget $\\Estar=\\prefaceNnomTarget\\,T_De_{\\mathrm{p}}$,\n'
    '$w_n\\sim U[0.3,0.9]$ and $\\ell_n\\sim U[0.5,0.95]$, over\n'
    '\\prefaceNnSeeds{} traffic seeds of $20\\,000$ slots.')
cut('\\subsubsection{The Mechanism, Directly Observed}', '\\subsubsection{Parameter Sweeps}',
    'results', end_inclusive=False)
cut('\\subsubsection{Parameter Sweeps}',
    '\\begin{figure}[t]\n\\tikzexternaldisable  % legend to name is incompatible with externalisation\n'
    '\\centering\n\\begin{tikzpicture}\n\\begin{groupplot}[group style={group size=2 by 1',
    'results', end_inclusive=False)
cut('\\begin{table}[t]\n\\centering\\scriptsize\n\\caption{\\nsSim{} Gains in percent',
    '\\end{table}\n', 'results')
cut('\\begin{table}[t]\n\\caption{\\nsSim{} Online estimation against FRESH',
    '\\end{table}\n', 'results')
# ---- Second round of moves (length)
supp['extra'] = []
cut('\\par \\emph{Computing $\\lambda$.}', 'Algorithm~\\ref{alg:bisect} lists the steps.\n', 'extra',
    replacement='\\par \\emph{Computing $\\lambda$.} The router seeks the price $\\lambda$ at\n'
    'which the expected energy per period of the policy maximizing\n'
    '\\eqref{eq:lagrangian} equals $\\Estar$, or $\\lambda=0$ if the budget is\n'
    'never reached. This energy does not rise as $\\lambda$ rises\n'
    '(Corollary~\\ref{cor:budget}), so $\\lambda$ is found by bisection before\n'
    'the router runs, and then held fixed (Algorithm~\\ref{alg:bisect}).\n')
cut('For example, with $w_n=0.5$ and $\\ell_n=0.8$, the beliefs are',
    'next one much less likely to succeed.\n', 'extra')
cut('\\par \\emph{Running the rule on the estimates.}', '\\begin{proposition}[Consistent estimates]',
    'extra', end_inclusive=False, replacement=r'''\par \emph{Running the rule on the estimates.} At the start of each period,
$n$'s belief is set to $\hat w_n$, and the router runs the rule of
Section~\ref{sec:index} with $\hat d_n$ and $\hat\ell_n$ in place of the
true values. Two safeguards keep the estimates from stalling: the belief
is kept at or above a floor $b_{\min}$, and a waiting item of negative
index is probed with a small probability $\epsilon$ when the slot's probe
is still free. Section~\ref{sapp:learning} of the supplementary material
gives the details.
''')
cut('\\begin{remark}[The estimates and the policy are coupled]', '\\end{remark}\n', 'extra')
cut('\\par In Table~\\ref{tab:cachegrid}, CALU\'s leads over the best rival and',
    'so the more a poor\neviction costs.\n', 'extra')

# ---- Related work subsections -> supplementary
supp['related'] = [cut('\\subsection{Caching Transient and Popular Content}', '\\par In summary, only FRESH~', None,
    end_inclusive=False,
    replacement='Section~\\ref{sapp:related} of the supplementary material reviews this\n'
    'work in detail.\n\n')]

# ---- Service-against-energy figure -> supplementary (length)
supp['curves'] = [cut('\\begin{figure}[t]\n\\tikzexternaldisable  % legend to name is incompatible with externalisation\n\\centering\n\\begin{tikzpicture}\n', '\\label{fig:curves}\n\\tikzexternalenable\n\\end{figure}\n', None)]
rep('(Fig.~\\ref{fig:curves}).', '(Fig.~\\ref{fig:curves} of the supplementary material).')

# ---- Accuracy of the analytical model -> supplementary (length)
supp['accuracy'] = [cut('\\subsection{Accuracy of the Analytical Model}\\label{sec:res-model}\n',
    '\\section{Conclusion}', None, end_inclusive=False)]

# ---- Shorter MDP derivations; the full text -> supplementary (length)
supp['short'] = []
supp['short'].append(cut('Each served request is counted once,\nin the slot where it is served, so the first term',
    'same mean over a period. ', None))
_lag = cut('&=\\max_{\\pi}\\ \\mathbb{E}_{\\pi}\\Big[\\sum_{t=0}^{T_D-1}R_t\\big(\\mathbf{s}^t,\\pi^t(\\mathbf{s}^t)\\big)\\Big]\\\\\n',
    'probe to $n\\in\\CS^t$, or nothing when the router waits.\n', None,
    replacement='&=\\max_{\\pi}\\ \\mathbb{E}_{\\pi}\\Big[\\sum_{t=0}^{T_D-1}R_t\\big(\\mathbf{s}^t,\\pi^t(\\mathbf{s}^t)\\big)\\Big].\n'
    '\\end{split}\n\\end{equation}\n'
    'Each request served in slot $t$ adds its RToF $T_R^t$~\\eqref{eq:utility},\n'
    'and each slot\'s energy is charged $\\lambda$ per joule; given\n'
    '$\\mathbf{s}^t$ and $a^t$, the mean of the bracket is\n'
    '$R_t(\\mathbf{s}^t,a^t)$~\\eqref{eq:reward}, which gives the second line.\n'
    'Section~\\ref{sapp:mdpdetails} of the supplementary material writes it\n'
    'out by the cases of~\\eqref{eq:reward}.\n')
supp['short'].append(_lag)
# In the supplementary the written-out objective is an align, so it may break across pages.
_lag_full = _lag.replace('R_t\\big(\\mathbf{s}^t,\\pi^t(\\mathbf{s}^t)\\big)\\Big]\\\\\n',
                         'R_t\\big(\\mathbf{s}^t,\\pi^t(\\mathbf{s}^t)\\big)\\Big]\\notag\\\\\n', 1)
_lag_full = _lag_full.replace('\\sum_{c\\in\\CS^t}d_c\\\\\n', '\\sum_{c\\in\\CS^t}d_c\\notag\\\\\n', 1)
_lag_full = _lag_full.replace('\\end{split}\n\\end{equation}\n', '\\label{eq:lagrangian-full}\n\\end{align}\n', 1)
assert _lag_full.count('\\notag') == 2 and '\\end{align}' in _lag_full, _lag_full[:400]
supp['short'].append(cut('\\par \\emph{Probing an item in the CS.} Suppose $n\\in\\CS^t$ and\n',
    'still spends $e_{\\mathrm{p}}$.\n', None,
    replacement='\\par \\emph{Probing an item in the CS.} A probe to $n\\in\\CS^t$ serves no\n'
    'request, since $\\PIT_n^t=0$ (Proposition~\\ref{prop:arrivals}), and\n'
    'changes neither the belief, the CS nor the PIT, but still spends\n'
    '$e_{\\mathrm{p}}$.\n'))

# ---- Population table and learning-run settings -> supplementary
supp['more'] = []
cut('\\begin{table}[t]\n\\caption{\\nsSim{} Paired PreFACE--FRESH difference', '\\end{table}\n', 'more')
cut('The\npriors are $\\hat\\ell^{0}=0.8$', '$\\eta=0.01$.\n', 'more',
    replacement='The settings are in Section~\\ref{sapp:learnres} of the supplementary material.\n')

# ---- Full per-period pseudocode -> supplementary
supp['algp'] = [cut('\\begin{algorithm}[!t]\n\\caption{PreFACE in period $g$', '\\end{algorithm}\n', None)]
rep('Algorithm~\\ref{alg:preface} lists one period of PreFACE. The per-slot',
    'Algorithm~\\ref{alg:preface} of the supplementary material lists one\nperiod of PreFACE. The per-slot')

# ---- Appendices
appx = cut('\\appendices\n', '% to the environment rather than before it.', None, end_inclusive=False)
app_a = appx[appx.index('\\section{The MDP of FRESH}'):appx.index('\\section{Proof of Theorem')]
app_b = appx[appx.index('\\section{Proof of Theorem'):]
supp['fresh'].append(app_a)

ABSTRACT = r'''We study an energy-constrained wireless edge Named Data Networking (NDN) router that retrieves time-sensitive sensor data from duty-cycling producers over a lossy channel. For each pending request, the router decides whether to probe again and which retrieved items to cache, to maximize the residual lifetime of delivered data under an average energy budget. We propose PreFACE, a price-driven forwarding and caching framework. We cast both decisions as one Markov decision process over each producer's availability, pending requests and cached copy, and price each probe's energy by Lagrangian relaxation. We show that, with the one-probe-per-slot limit relaxed and each reply credited at the item's demand rate, this process splits into per-item optimal stopping problems, each solved by a demand-weighted threshold rule. For a finite Content Store, our cache replacement policy accounts for popularity, residual freshness and the energy to re-fetch each item. When the channel, duty-cycling and popularity statistics are unknown, PreFACE learns them from its own probes and the requests it sees, and the estimates converge almost surely. In ndnSIM, PreFACE achieves \prefaceNpopNomLuSATRel\% higher success rate and \prefaceNpopNomLuJRel\% more freshness than FRESH, and its cache replacement policy achieves up to \prefaceNcfCaluOverCfpcHi\% higher success rate than existing transient-content caching schemes.'''
# ---- TGCN front matter: abstract <= 200 words, one paragraph, no citations;
# footnote wording; no stale arXiv comment.
_ai = body.index('\\begin{abstract}\n') + len('\\begin{abstract}\n')
_aj = body.index('\\end{abstract}')
body = body[:_ai] + ABSTRACT + '\n' + body[_aj:]
rep('A part of this work namely, FRESH, was presented in part at the ACM International',
    'A preliminary version of this work, FRESH, was presented at the ACM International')
rep('% arXiv preprint: no journal header; the short title runs on both pages.\n',
    '% Running head: the journal line, as in IEEE\'s journal template.\n')
# Running head as in IEEE's journal template: the journal line (every page of
# the one-sided review PDF; left pages of the two-column build), author and
# short title on right pages of the two-column build.
_mi = body.index('\\markboth{')
_mj = body.index('\n', body.index('}%\n{', _mi) + 4)
body = body[:_mi] + (
    '\\markboth{IEEE Transactions on Green Communications and Networking,'
    '~Vol.~XX, No.~X, Month~2026}%\n'
    '{Buchipalli \\MakeLowercase{\\textit{et al.}}: Price-Driven Forwarding '
    'and Caching for an Edge NDN Router}') + body[_mj:]

# ---- Organisation paragraph: point to the supplementary material
rep('\\par The rest of this paper is organized as follows.',
    r'''\par \emph{What is new beyond FRESH.} FRESH~\cite{fresh} decides, for one
request, how long to keep probing producers whose identity it must search
for, with a fixed cost per probe. PreFACE solves a different problem: many
consumers with random requests merged in the PIT, a CS and an average
energy budget, in one MDP
(\eqref{eq:joint-state}--\eqref{eq:lagrangian}). We prove that a probe to
a cached item is never useful (Proposition~\ref{prop:reduced}) and that,
with energy priced and the one-probe limit relaxed, this MDP splits into
per-item stopping problems whose threshold holds over a request set that
changes every slot (Theorem~\ref{thm:decomp}); the demand weight is a
result of this split, not an assumption. FRESH is the one-request,
equal-popularity case (Remark~\ref{rem:reductions}).

\par The rest of this paper is organized as follows.''')
rep('Section~\\ref{sec:conclude} concludes the work and highlights some future\ndirections.',
    'Section~\\ref{sec:conclude} concludes the work and highlights some future\n'
    'directions. The supplementary material gives the notation, illustrative\n'
    'figures, the full proofs and derivations, the retention chain, FRESH\'s\n'
    'MDP and additional results.')
rep('Table~\\ref{tab:notation} lists the notation\nused throughout this paper.',
    'Table~\\ref{tab:notation} of the supplementary material lists the\nnotation used throughout this paper.')
rep('\\appendices', '') if '\\appendices' in body else None

# ---------------- supplementary body ----------------
def s_join(k):
    return '\n'.join(supp[k])

deriv = s_join('deriv')
deriv = deriv.replace('\\begin{equation}\\label{eq:index}\n\\Delta(n,t)=d_n\\,b_n^t\\,\\ell_n\\,T_R^t-\\lambda e_{\\mathrm{p}},\n\\end{equation}',
                      '\\begin{equation}\n\\Delta(n,t)=d_n\\,b_n^t\\,\\ell_n\\,T_R^t-\\lambda e_{\\mathrm{p}},\\tag{\\ref{M-eq:index}}\n\\end{equation}')
assert '\\label{eq:index}' not in deriv
deriv = deriv.replace('\\label{eq:bellman}', '\\tag{\\ref{M-eq:bellman}}')
deriv = deriv.replace('\\end{subequations}\n', '')
assert '\\label{eq:bellman}' not in deriv

proofs4 = supp['proofs4']
p1, p2, alg, red = proofs4
x_lambda, x_belief, x_learn, x_rem, x_grid = supp['extra']
x_learn = x_learn + '\n' + x_rem
x_lambda = x_lambda.replace('\\par \\emph{Computing $\\lambda$.} ', '')
red = red.replace('\\subsection{From PreFACE\'s MDP Back to FRESH}\\label{sec:mdp-reduce}',
                  '\\subsection{From PreFACE\'s MDP Back to FRESH (Section~\\ref{M-sec:mdp-joint})}\\label{sec:mdp-reduce}')

pf = supp['proofs']
p_cor, p_ret, p_learn = pf
app_b_body = app_b.replace('\\section{Proof of Theorem~\\ref{thm:decomp}}\\label{app:proof}', '')

ret = supp['retention']
results = supp['results']
r_params, r_mech, r_sweeps, r_grid, r_learn = results
r_mech = r_mech.replace('\\subsubsection{The Mechanism, Directly Observed}',
                        '\\subsection{The Mechanism, Directly Observed}')
r_sweeps = r_sweeps.replace('\\subsubsection{Parameter Sweeps}', '\\subsection{Parameter Sweeps}')

supp_body = r'''
\section{Related Work in Detail}\label{sapp:related}
This section expands Section~\ref{M-sec:related}.
''' + supp['related'][0] + r'''
\section{Notation}\label{sapp:notation}
Table~\ref{tab:notation} lists the notation of the main paper.
''' + s_join('notation') + r'''

\section{Illustrations of the Model}\label{sapp:figs}
Fig.~\ref{fig:mdp-generic}
shows one slot of PreFACE's MDP, and Fig.~\ref{fig:mdp-example} one
sample period with a finite CS (Section~\ref{M-sec:base-ext}).
\par \emph{The belief, by example.} ''' + x_belief + s_join('figs') + r'''

\section{Proofs and Details for Section~\ref{M-sec:base-ext}}\label{sapp:proofs4}
\subsection{Details of the MDP Formulation}\label{sapp:mdpdetails}
\par \emph{The stage reward~\eqref{M-eq:reward}.} ''' + supp['short'][0] + r'''

\par \emph{The objective~\eqref{M-eq:lagrangian}, written out.} By the
cases of~\eqref{M-eq:reward}, the objective~\eqref{M-eq:lagrangian} is
{\allowdisplaybreaks
\begin{align}
&\max_{\pi}\ \mathbb{E}_{\pi}\Big[\sum_{t=0}^{T_D-1}\Big(\sum_{l\text{ served in }t}\!\!T_R^t-\lambda E^t\Big)\Big]\notag\\
''' + _lag_full + r'''}
\par \emph{Probing an item in the CS.} ''' + supp['short'][2].replace('\\par \\emph{Probing an item in the CS.} ', '') + r'''
\subsection{Proof of Proposition~\ref{M-prop:arrivals}}
''' + p1 + r'''
\subsection{Proof of Proposition~\ref{M-prop:reduced}}
''' + p2 + r'''
\subsection{Bisection for the Price}
This section details the computation of $\lambda$
(Section~\ref{M-sec:problem}). ''' + x_lambda + alg + '\n' + red + r'''

\section{Derivation of the Per-Item Bellman Equation}\label{sapp:deriv}
This section derives the per-item equation~\eqref{M-eq:bellman} from the
Bellman equation~\eqref{M-eq:bellman-joint} under (S1)--(S2)
(Section~\ref{M-sec:lagrangian}).

''' + deriv + r'''

\section{Proofs for Sections~\ref{M-sec:forwarding}--\ref{M-sec:learning}}\label{sapp:proofs}
\subsection{Proof of Theorem~\ref{M-thm:decomp}}\label{app:proof}
''' + app_b_body + r'''
\subsection{Proof of Corollary~\ref{M-cor:budget}}
''' + p_cor + r'''
\subsection{Proof of Proposition~\ref{M-prop:retention-td}}
''' + p_ret + r'''
\subsection{Proof of Proposition~\ref{M-prop:learn}}
''' + p_learn + r'''

\section{The Retention Chain}\label{sapp:retention}
Fig.~\ref{fig:retchain} draws the retention chain of an item under LU or
CALU, used by Proposition~\ref{M-prop:retention-td}.
''' + '\n'.join(ret) + r'''

''' + s_join('fresh') + r'''

\section{The Complete Policy}\label{sapp:algp}
Algorithm~\ref{alg:preface} lists one period of PreFACE
(Section~\ref{M-sec:algorithms}).
''' + supp['algp'][0] + r'''

\section{Running PreFACE on the Estimates}\label{sapp:learning}
This section details how the router of Section~\ref{M-sec:learning} runs
the forwarding rule on its estimates.
''' + x_learn + r'''

\section{Additional Results}\label{sapp:results}
Table~\ref{tab:params} lists the nominal configuration of
Section~\ref{M-sec:setup}.
''' + r_params + '\n' + r_mech + '\n' + r_sweeps + r'''
''' + supp['accuracy'][0].rstrip('\n') + r'''

\subsection{Service Against Energy}
Fig.~\ref{fig:curves} shows the service of PreFACE against its realized
energy as its price is swept (Section~\ref{M-sec:res-case2}).
''' + supp['curves'][0] + r'''
\subsection{Retention Grid}
Table~\ref{tab:cachegrid} reports the retention suite of
Section~\ref{M-sec:res-retention} over $T_D$, $\cH$ and $z$.
''' + x_grid + r_grid + r'''
\subsection{Sampling Over Producer Populations}
Table~\ref{tab:worlds} reports the paired comparison of
Section~\ref{M-sec:res-worlds} over the producer populations.
''' + supp['more'][0] + r'''
\subsection{Learning the Parameters Online}\label{sapp:learnres}
Table~\ref{tab:learning} details the learning results of
Section~\ref{M-sec:res-learning}. ''' + supp['more'][1] + r_learn

# ---------------- cross-document references ----------------
lab = re.compile(r'\\label\{([^}]+)\}')
main_labels = set(lab.findall(body))
supp_labels = set(lab.findall(supp_body))
dup = main_labels & supp_labels
assert not dup, dup


def prefix_refs(text, labels, pfx):
    def f(m):
        cmd, name = m.group(1), m.group(2)
        return '\\%s{%s%s}' % (cmd, pfx if name in labels else '', name)
    return re.sub(r'\\(ref|eqref)\{([^}]+)\}', f, text)


body = prefix_refs(body, supp_labels, 'S-')
supp_body = prefix_refs(supp_body, main_labels, 'M-')
supp_body = supp_body.replace('Appendix~\\ref{', 'Section~\\ref{')

# report refs that resolve nowhere
allref = set(re.findall(r'\\(?:ref|eqref)\{([^}]+)\}', body + supp_body))
missing = [r for r in allref if not (r in main_labels or r in supp_labels or r.startswith(('S-', 'M-'))
                                     or r.endswith('legend'))]
print('unresolved refs:', missing)
for r in allref:
    if r.startswith('S-') and r[2:] not in supp_labels:
        print('bad S- ref', r)
    if r.startswith('M-') and r[2:] not in main_labels:
        print('bad M- ref', r)

# ---------------- write files ----------------
os.makedirs(OUT, exist_ok=True)
HDR = '% Generated from PreFACE.tex for the IEEE TGCN submission.\n'
open(os.path.join(OUT, 'preface_tgcn_preamble.tex'), 'w').write(HDR + preamble)
open(os.path.join(OUT, 'PreFACE_TGCN_body.tex'), 'w').write(HDR + body)

main_tpl = r'''\pdfminorversion=7
%% %(what)s
\documentclass[%(opts)s]{IEEEtran}
\input{preface_tgcn_preamble}
%% Cross-references to the supplementary material (Fig. S1, Section S-II, ...).
\usepackage{xr}
\externaldocument[S-]{PreFACE_TGCN_supplementary}
\begin{document}
\input{PreFACE_TGCN_body}
\end{document}
'''
# PreFACE_TGCN.tex (the file to upload) is ONE self-contained file, written
# by flatten_tgcn.py from the preamble, results/, the body and the .bbl.
# build.sh reruns it after each build so the numbers and references are fresh.
shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'flatten_tgcn.py'),
            os.path.join(OUT, 'flatten_tgcn.py'))
import subprocess
subprocess.run([sys.executable, os.path.join(OUT, 'flatten_tgcn.py')], check=True)
open(os.path.join(OUT, 'PreFACE_TGCN_double_column.tex'), 'w').write(main_tpl % dict(
    what='Same paper in the two-column IEEE Transactions format.',
    opts='journal,twoside'))

title_i = body.index('\\title{')
title_j = body.index('\\maketitle')
front = body[title_i:title_j]
title = front[front.index('\\title{'):front.index('\\author{')]
supp_title = title.replace('\\title{', '\\title{Supplementary Material for\\\\ ``', 1)
supp_title = supp_title.rstrip()
assert supp_title.endswith('}')
supp_title = supp_title[:-1] + "''}\n"
author = front[front.index('\\author{'):front.index('\\markboth')]
author = re.sub(r'%\n\\thanks\{.*', '}', author, flags=re.S)
markboth = front[front.index('\\markboth'):]

supp_tex = r'''\pdfminorversion=7
%% Supplementary material: single column, double spaced, 12 pt, like the main paper.
\documentclass[journal,12pt,draftclsnofoot,onecolumn]{IEEEtran}
\input{preface_tgcn_preamble}
\usepackage{xr}
\externaldocument[M-]{PreFACE_TGCN}
%% Supplementary numbering: Section S-I, Fig. S1, Table S-I, (S1), Algorithm S1.
\renewcommand{\thesection}{S-\Roman{section}}
\renewcommand{\thefigure}{S\arabic{figure}}
\renewcommand{\thetable}{S-\Roman{table}}
\renewcommand{\theequation}{S\arabic{equation}}
\renewcommand{\thealgorithm}{S\arabic{algorithm}}
\renewcommand{\theapproximation}{S\arabic{approximation}}
\begin{document}
''' + supp_title + author + markboth + r'''\bstctlcite{PrefaceBSTcontrol}
\maketitle
\noindent Equations, figures, tables and results numbered without ``S''
refer to the main paper.
''' + supp_body + r'''

\AtBeginEnvironment{thebibliography}{\renewcommand{\baselinestretch}{1.0}\small}
\bibliographystyle{IEEEtran}
\bibliography{ref}
\end{document}
'''
# The supplementary source carries no comments (they named internal scripts).
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flatten_tgcn import strip_comments
open(os.path.join(OUT, 'PreFACE_TGCN_supplementary.tex'), 'w').write(strip_comments(supp_tex))
print('main labels', len(main_labels), 'supp labels', len(supp_labels))
