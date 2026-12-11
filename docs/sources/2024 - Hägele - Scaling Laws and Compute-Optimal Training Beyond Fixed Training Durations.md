# Scaling Laws and Compute-Optimal Training Beyond Fixed Training Durations

- **Authors, year, venue:** A. Hägele, E. Bakouch, A. Kosson, L. Ben Allal,
  L. Von Werra, M. Jaggi (EPFL, Hugging Face), 2024, NeurIPS 2024; arXiv
  2405.18392v3 (17/10/2024)
- **Link:** [10.48550/arXiv.2405.18392](https://doi.org/10.48550/arXiv.2405.18392)
  (arXiv 2405.18392); code at
  [epfml/schedules-and-scaling](https://github.com/epfml/schedules-and-scaling/)
- **Access:** open (arXiv)
- **Read:** full text, all 26 pages: sections 1–8, references, appendices A
  (experimental details, Tables 1–3) and B (additional results, Figures 15–30,
  Tables 4–5). The text was extracted from the PDF, so figures were read
  through their captions, legends and axis labels only; no value was read off
  a plot.

## What it is

A study of learning-rate schedules for training language transformers. The
usual cosine schedule gives its best model only at the end of a cycle whose
length must be fixed in advance. The paper tests the alternative "constant
learning rate + cooldown" (also called trapezoidal or warmup-stable-decay,
WSD): warmup, a long phase at constant LR, then a short final phase where the
LR drops, usually to zero (section 3, Eq. 1, Figure 2). It compares cooldown
shapes and lengths, checks whether weight averaging (SWA) or a schedule-free
optimiser can replace the cooldown (section 4), and shows that scaling-law
studies can reuse one constant-LR run per model size, cutting their compute
roughly in half (section 5).

## Numbers we use

- **Cooldown vs cosine** (section 3.2, Figure 3, Figure 15): a 210M model,
  same warmup and length, cosine replaced by constant LR plus a linear
  cooldown to zero over the last 20% of steps. The best cooldown run and the
  best cosine run reach almost the same validation perplexity at 22k, 33k and
  44k steps. The cooldown run is slightly less sensitive to the LR, and its
  best LR is about half the best cosine peak LR (Figure 3 right). The same
  agreement holds for 1B models on downstream benchmarks (section 3.3,
  Figure 8, Tables 4–5), for an 8B run (Figure 9), across 33M–360M models
  (section 5, Figure 12) and on OpenWebText2 (Appendix B.4, Figure 27).
  Takeaways 1 and 3.
- **What happens during the cooldown** (section 3.2, Figures 3, 15, 16): the
  loss drops sharply as soon as the LR starts to fall, on both training and
  validation data, and the drop follows the shape of the LR curve. Moving in a
  straight line between the weights before and after the cooldown gives the
  same smooth drop (Figure 7): the model settles into a nearby basin
  (Takeaway 4). The paper does not give a number for the gain over staying at
  constant LR; it is shown only in the curves (Figures 3, 10 left, 15).
- **Cooldown shape** (section 3.2, Eq. 1-sqrt, Figure 4; Appendix B.1,
  Figures 16–18): the LR is multiplied by 1 − sqrt(x), where x goes from 0 to
  1 over the cooldown, so it ends at zero. This (1-sqrt) shape beat linear in
  every test (different LRs, 10% and 20% cooldowns, several stopping points),
  and the advantage grows with training length (Figure 4, 200k steps).
  Also tested and worse: cosine-shaped, mirrored cosine, 1 − x² (Figure 16).
  Exponents a in 1 − x^a: 0.3–0.4 are close to 0.5, while 0.1–0.2 are clearly
  worse because the LR stays too low for too long (Figure 18). Takeaway 2.
- **Cooldown length** (section 3.2, Figure 5; Appendix B.1, Figures 19–21):
  - 124M model, 15k–50k steps: the cooldown beats cosine somewhere between
    10% and 20% of total steps; the gain flattens around 20%, and a cooldown
    over most of training stops helping (Figure 5; same with an LR sweep,
    Figure 5 right). The 210M repeat (22k–67k steps) shows a parabola-shaped
    curve of perplexity against cooldown fraction (Figure 19).
  - The authors use 20% for the rest of the paper (section 3.2).
  - For long runs the needed fraction shrinks, because what matters is enough
    absolute steps: a (1-sqrt) cooldown of 10k steps (5%) out of 200k almost
    matches cosine (Figure 6; absolute steps in Figure 20).
  - The best LR found for a 20% cooldown also works for a 10% cooldown
    (Figure 21).
  - On 1B downstream benchmarks, going from a 5% to a 20% cooldown did not
    necessarily improve the scores (Appendix B.5, Table 5).
- **Final LR** (section 3.2, Appendix B.1, Figure 22; Figure 28): decaying
  cosine to (almost) zero instead of 10% lowers the loss to match (1-sqrt),
  but on 1B benchmarks it saturates early and can hurt the scores. The authors
  conclude that peak and final LR should be chosen (ideally swept)
  separately.
- **SWA instead of a cooldown** (section 4.1, Figure 10; section 5,
  Figure 12):
  - Method: training is split into windows of h = 500 steps, the weights are
    averaged inside each window and saved every h steps, so longer averages
    (like "latest weight averaging", LAWA) can be built afterwards. Windows of
    2500 steps or less worked best. An exponential moving average (EMA) did
    worse than SWA and is not reported.
  - Result: SWA on a constant-LR run gives a large improvement, but it does
    not reach the loss of an explicit cooldown; it narrows the gap without
    closing it (Figure 10 left, Takeaway 5). SWA also improves a cosine run,
    and its intermediate averages lie close to shorter cosine runs
    (Figure 10 right).
  - At scale (33M–360M), the linear fit of cosine perplexity against
    cooldown perplexity is y = 0.99x + 0.23, against SWA-on-constant
    perplexity y = 0.99x − 0.30; the authors read the negative offset as
    confirming that averaging does not fully match a cooldown (section 5,
    Figure 12 right).
- **Schedule-free optimiser** (section 4.2, Figure 11): sensitive to its
  momentum parameters; with (0.95, 0.99) it does very well, with (0.9, 0.95)
  its loss even rises near the end. Both settings are matched or beaten by
  the cooldown.
- **Optimiser and warmup** (section 2; Appendix A.1, A.2, Tables 2–3):
  AdamW, (β1, β2) = (0.9, 0.95), decoupled weight decay 0.1, gradient
  clipping 1.0, mixed precision (bfloat16). Linear warmup (Eq. 1) of 300 steps
  for most runs, 1000–3000 steps for runs above 100k steps; 2000 (1B) and
  1000 (8B). Batch about 0.1M tokens (200 sequences of 512 tokens) for the
  small models. In the scaling runs the constant LR is half the cosine peak
  LR (e.g. 1e-3 cosine, 5e-4 constant) with a 20% linear cooldown (section 5,
  Table 2).
- **Retrospective cooldown** (section 3.1): the cooldown can be started later
  from any saved constant-LR checkpoint; the checkpoint from before the
  cooldown can be used to continue training at the high LR, avoiding the loss
  spikes of re-warming a decayed LR.

## What it means for DECADE

Our case: IRENE trained with Adam at a constant LR of 1e-4, batch 32, for a
fixed time budget ending Monday 07:39 (about 3.8·10⁴ optimiser steps).

**Decision (Federico, 11/12/2026, #112):** no cooldown on configuration A,
which stays in the paper's setting at a constant rate and goes on from there
in the next windows; the gain of a cooldown for IRENE is not known (the paper
measured language transformers). It can come back as a measured experiment
against the constant rate on validation. The notes below are the reading
that led to the question.

- **A cooldown is the option the paper supports best.** Resuming from a
  constant-LR checkpoint on Sunday and decaying the LR to zero over the last
  part of the run is exactly the "retrospective cooldown" of section 3.1.
  Our total length (~38k steps) lies inside the range of the paper's
  small-model runs (15k–67k steps, Figures 5 and 19), where the cooldown
  matched or beat cosine at 10–20% of the steps.
- **Length:** 10–20% of 3.8·10⁴ steps is about 3,800–7,600 steps; 20% is the
  paper's default (section 3.2). The 5% result (Figure 6) comes from a
  200k-step run and relies on enough absolute steps, so it may not carry over
  to a run as short as ours.
- **Shape:** (1-sqrt) to zero was better than linear in every test of the
  paper (Figures 4, 16–17); linear to zero is the simpler, also tested
  choice. The cooldown starts from the current LR (1e-4); the paper does not
  suggest raising or lowering it before decaying.
- **Keep the pre-cooldown checkpoint** (section 3.1), so the constant-LR run
  can be continued later without re-warming.
- **Averaging the latest checkpoints** (LAWA-like, section 4.1) costs no
  extra training and improves on the last constant-LR weights, but in the
  paper it narrows the gap to a cooldown without closing it (Figure 10,
  Figure 12, Takeaway 5). It is a fallback if a cooldown cannot be run, or an
  additional comparison. The windows that worked were ≤ 2500 steps; how many
  of our checkpoints fall inside such a window depends on our saving
  interval.
- **Expected gain:** the paper shows a sharp loss drop during the cooldown but
  gives no number for it, so it cannot tell us how much IRENE's loss or
  skill scores will improve; this has to be measured on our validation set.

## Limits

- The models are decoder-only language transformers (33M–8B parameters)
  trained on text (SlimPajama, FineWeb, OpenWebText2) with next-token
  cross-entropy; IRENE is a ConvGRU ensemble trained on radar fields with a
  different loss. Whether the same gains hold for it is not tested here.
- Optimiser: AdamW with weight decay 0.1 and β2 = 0.95, gradient clipping 1.0;
  we use Adam with a constant LR of 1e-4. The paper also tunes the peak LR
  per schedule (best cooldown LR about half the best cosine LR, Figure 3);
  our LR was not chosen this way.
- Batch sizes are much larger (about 0.1M–2M tokens per step) and all runs
  are single passes over large text corpora.
- The authors do not claim the schedule is optimal (section 8), note that
  behaviour may be more brittle at larger scale or much longer training
  (section 6), and say the effect of the cooldown shape needs more work
  (Appendix B.1).
- The improvement from the cooldown and the SWA gap are given only as curves
  and as the Figure 12 linear fits, not as tabulated loss differences.
