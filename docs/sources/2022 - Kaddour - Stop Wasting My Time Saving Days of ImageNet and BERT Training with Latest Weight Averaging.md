# Stop Wasting My Time! Saving Days of ImageNet and BERT Training with Latest Weight Averaging

- **Authors, year, venue:** J. Kaddour (Centre for Artificial Intelligence,
  University College London), 2022, arXiv preprint 2209.14981v2 (6/10/2022),
  marked "Preprint. Under review"
- **Link:** [arXiv 2209.14981](https://arxiv.org/abs/2209.14981),
  DOI [10.48550/arXiv.2209.14981](https://doi.org/10.48550/arXiv.2209.14981);
  code and checkpoints at
  [jeankaddour/lawa](https://github.com/jeankaddour/lawa) (footnote 1)
- **Access:** open (arXiv); the PDF states no licence
- **Read:** full text (10 pages: sections 1–5, references, appendices A–C).
  Figures 1–6 were read from the rendered pages; values marked "by eye" are
  read off the plots and are not stated in the text. The code repository was
  not checked.

## What it is

A short paper (4 pages of main text) proposing LAtest Weight Averaging (LAWA): during
training, keep the last k checkpoints and use their uniform average instead of
the current weights. The aim is speed (reaching a given loss or accuracy in
fewer epochs), not only final quality. The method is post-hoc on the saved
weights: the training run itself is not changed (Algorithm 1, section 2). The
motivation is the Polyak–Juditsky result that averaging iterates that oscillate
around a minimum lands closer to it (section 1); the paper argues that averaging
everything (SWA-style running average) is sub-optimal in the middle of training,
because the weights are still moving a lot, hence "latest k only".

## Numbers we use

- **The method** (section 2, Algorithm 1):
  - one checkpoint at the end of each epoch, in a queue of length k;
  - LAWA at epoch E = plain mean of the weights of epochs E−k+1 … E (uniform
    coefficients);
  - checkpoints kept in RAM or on disk, moved to GPU only for evaluation;
  - the averaged model is evaluated only; training continues from the
    ordinary (non-averaged) weights.
- **Choice of k** (section 2, Figure 2; section 4):
  - default k = 6 works well in both main experiments;
  - k > 16 gives worse results, and large k hurts most early on;
  - otherwise "fairly insensitive" to k: in Figure 2(a) (ImageNet, epochs
    40–90) k = 5, 6, 16 are close and k = 21 is lower; in Figure 2(b)
    (RoBERTa, steps 10k–25k) k = 20 is worst early, k = 6 slightly worst at the
    end (by eye);
  - near the end of training larger k does better, which the author proposes
    as future work (a scheduler for k, section 4).
- **Checkpoint spacing** (section 2): always one epoch in this paper. For
  sub-one-epoch training (very large data) the author suggests saving every ν
  steps and says ν then has to be tuned; an alternative heuristic is to save a
  checkpoint whenever the validation loss has not improved. No value of ν is
  tested.
- **Uniform vs exponential weights** (appendix C, Figure 6): on ResNet34 /
  CIFAR-100, 3 seeds, k = 10, uniform averaging is slightly better than an
  exponential moving average with α = 0.9 (equation 1); the difference is
  small.
- **BatchNorm** (section 2; section 3.1): the averaged weights have no valid
  BN statistics. Options: recompute them with one inference pass over the
  training set (done for ImageNet, section 3.1) or copy the statistics of the
  latest checkpoint. The author saw no large difference between the two,
  possibly because only the latest k checkpoints are averaged.
- **Experiments and optimisers** (section 3; appendix B):
  - ResNet50 / ImageNet (section 3.1): SGD, momentum 0.9, cosine LR schedule,
    90 epochs, ~26 min per epoch on 4× RTX 3090; LAWA k = 5 in Figure 1(a).
    Batch size and initial LR are not given (official PyTorch recipe);
  - RoBERTa-Base / WikiText-103 MLM (section 3.2): **Adam**, batch 2048,
    200 epochs, 10k warm-up steps, peak LR 5·10⁻⁴, then **polynomial decay**
    (fairseq recipe), ~10 min per epoch; LAWA k = 10 in Figure 1(b). The
    steps axis implies roughly 125 steps per epoch (our estimate from the
    Figure 1(b) arrows: ~45 epochs ≈ 5.5k steps), so each checkpoint is
    ~125 Adam steps apart;
  - ResNet34 / CIFAR-100 (appendix B): SGD, momentum 0.9, batch 256, cosine
    schedule from η = 0.1, 200 epochs, 3 seeds; LAWA k = 10.
  - No experiment uses a constant learning rate, and the paper does not test
    whether the gain depends on the schedule; it lists "when is LAWA
    effective as a function of the optimisation hyper-parameters" as an open
    question (section 4).
- **Gains** (Figure 1, sections 3.1–3.2, appendices A–B):
  - ImageNet: ~66% top-1 validation accuracy reached ~40 epochs (~68 GPU
    hours) earlier than SGD (final accuracy ~76%); the head start shrinks
    towards the end and the best accuracy is not reached much earlier
    (section 3.1). Figure 3 (top-5 accuracy, losses) shows the same pattern;
    curves meet at epoch ~90 (by eye);
  - RoBERTa: Adam's final best validation loss reached ~45 epochs (~30 GPU
    hours) earlier; the final validation loss of LAWA is "noticeably" better
    than Adam's (section 3.2). Figure 1(b) also marks ~78 epochs / ~52 h on
    the training loss. By eye, final validation MLM loss ~1.89 (LAWA) vs
    ~1.97 (Adam);
  - CIFAR-100: high test accuracy reached ~90 epochs earlier than SGD and
    Lookahead (appendix B, Figure 5); final test accuracy and loss are the
    same for all methods once the cosine schedule ends (by eye, epoch ~150
    onward).
- **When it helps** (sections 1, 4; appendix A, Figure 4):
  - the target is the "middle stage": after the first, very unstable steps
    and before convergence;
  - in the very early phase LAWA is worse than the plain optimiser
    (Figure 4, RoBERTa: worse until roughly 6–7k of ~25k steps, by eye);
  - with SGD + cosine decay the advantage fades as the LR goes to zero
    (sections 3.1, appendix B); with Adam + polynomial decay an advantage
    remains at the end (section 3.2).
- **Not working cases** (section 4): the author notes that weight averaging
  has had negative results for final performance in earlier work (his
  reference 16), so speed-ups are not guaranteed.

## What it means for DECADE

Our run: Adam, constant LR 10⁻⁴, batch 32, ~3.8·10⁴ steps (~1.9 epochs of
~651k samples, so ~20k steps per epoch), a checkpoint every 250 steps
(~27 min), all kept. We would average the latest k checkpoints once, after
training.

- **Same operation as LAWA at the last epoch.** Our plan is exactly
  θ_LAWA computed once at the end (section 2): uniform mean of the latest k
  checkpoints, no retraining, optimiser states not needed. The paper's warning
  about continuing training from the average (section 4) does not apply.
- **Our spacing is not the paper's.** The paper always spaces checkpoints by
  one full epoch; ours are 250 steps apart (8,000 samples, ~1.2% of an
  epoch). This is the "sub-one-epoch" case of section 2, for which the paper
  says only that the spacing must be tuned and gives no value. The paper's
  k = 6 (or k ≤ 16) therefore cannot be copied as such: 6 of our checkpoints
  cover 1,500 steps (~2.7 h, ~0.07 epoch), whereas 6 paper checkpoints cover
  6 full epochs. The closest data point is RoBERTa with Adam (~125 steps
  between checkpoints, our estimate from Figure 1(b)), averaged over k = 10.
  With our saved checkpoints, both k and the spacing (using every checkpoint,
  or every 2nd, 4th, …) can be chosen after training on the validation set
  without new runs; which values to try is not given by the paper.
- **Constant LR is not tested.** All three experiments decay the LR (cosine
  or polynomial). The paper's evidence is that the gain is largest while the
  weights are still moving and fades for SGD as the cosine LR reaches zero
  (sections 3.1, appendix B). A constant LR never anneals, so our end of
  training is closer to the paper's "middle stage" than to its converged end;
  this suggests averaging may help, but it is our inference, not a result of
  the paper (section 4 lists the dependence on hyper-parameters as open).
- **Early checkpoints must not enter the average.** LAWA is worse during the
  unstable early phase (Figure 4). Averaging only the latest checkpoints of a
  ~3.8·10⁴-step run avoids this; it also argues against a very large k.
- **BatchNorm.** If IRENE has BatchNorm layers, the paper's two options are
  recomputing the statistics with a pass over training data or copying those
  of the last checkpoint (section 2); it saw little difference. The paper
  says nothing about GroupNorm/LayerNorm or recurrent (ConvGRU) models.
  Checked in IRENE's code (15/12/2026, `convgru_ensemble/`, review of #117):
  it has no BatchNorm or other normalisation layer, so neither option is
  needed (`docs/method.md`, *Choosing the model*).
- **Selection must be honest.** The paper plots validation curves for several
  k (Figure 2). If we pick k and spacing on our validation split, the final
  scores must still come from the test split.

## Limits

- Short preprint ("under review"), single author; not peer-reviewed in this
  version.
- Main experiments (Figures 1–4) are single runs without error bars; only the
  CIFAR-100 appendix uses 3 seeds.
- Only classification and masked language modelling; no regression,
  generative, probabilistic-ensemble or recurrent model, no nowcasting.
- No constant-LR run, no study of the schedule, no tested sub-epoch spacing
  ν; the guidance on k is from two tasks (Figure 2).
- Gains are reported mostly as "epochs/GPU hours earlier" from plots; few
  exact final numbers are given, so several values here are read by eye.
- Some training details are missing (ImageNet batch size and initial LR).
- Appendix C's exponential variant (equation 1) is a running average over all
  epochs, while the text says k = 10 for both; how k enters the exponential
  variant is not explained.
