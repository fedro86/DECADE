# Averaging Weights Leads to Wider Optima and Better Generalization

- **Authors, year, venue:** P. Izmailov, D. Podoprikhin, T. Garipov, D. Vetrov,
  A. G. Wilson (Cornell; Higher School of Economics; Samsung AI Center Moscow;
  Lomonosov Moscow State University), 2018, arXiv preprint 1803.05407v3
  (25/2/2019); the PDF does not print the conference name
- **Link:** [arXiv 1803.05407](https://arxiv.org/abs/1803.05407),
  DOI [10.48550/arXiv.1803.05407](https://doi.org/10.48550/arXiv.1803.05407)
- **Access:** open (arXiv)
- **Read:** full text, 12 pages: abstract, sections 1–5, references and
  appendix A.1–A.2 (Algorithm 1, Tables 1–2, Figures 1–9 captions). The plots
  were read only through their captions and the text; values read off the
  curves are not used here.

## What it is

The paper introduces Stochastic Weight Averaging (SWA): take a network that
has already been trained, keep training it with SGD at a constant or
cyclical learning rate, and use the plain (equal-weight) mean of the weights
visited along the way as the final model. The argument is geometric: SGD at a
high or cyclical rate moves around the edge of a wide region of good
solutions, and the mean of those points lies nearer its centre, where the
test error is lower even if the training loss is slightly higher
(sections 3.1, 3.4, 3.6). The authors also show that the averaged model gives
nearly the same predictions as an ensemble of the same snapshots (Fast
Geometric Ensembling, FGE), but at the cost of one model (section 3.5). Tests
are image classification only (CIFAR-10, CIFAR-100, ImageNet).

## Numbers we use

- **The procedure** (section 3.2, Algorithm 1):
  - start from a pretrained model ŵ, trained with the usual decaying schedule
    for the full budget B or stopped early (e.g. 0.75 B) without changing the
    schedule; B is the number of epochs after which conventional SGD no
    longer improves (section 4.1);
  - from ŵ, train on with a new schedule: constant rate α1, or a cycle that
    falls linearly from α1 to α2 over c iterations and then jumps back to α1
    (section 3.1, Figure 2);
  - snapshot the weights once per epoch (constant rate) or at the end of each
    cycle, i.e. at the lowest rate (cyclical);
  - the average is a running equal-weight mean; in Algorithm 1 it is
    initialised with ŵ itself, so the starting point counts as the first
    member;
  - cost: one extra copy of the weights, an update at most once per epoch
    (section 3.3).
- **BatchNorm** (section 3.2, last step of Algorithm 1): the running
  mean and variance stored in BatchNorm layers do not match the averaged
  weights, so after averaging one more pass over the training data is made
  in training mode to recompute them. The paper states this step only for
  networks that use batch normalisation and says nothing about other
  normalisation layers.
- **Schedules actually used** (appendix A.1): conventional SGD has momentum
  0.9 and a rate held at α1 for 0–0.5 B, decreased linearly to 0.01 α1 by
  0.9 B, then held. SWA rates: constant 0.01 (VGG-16, WRN-28-10), constant
  0.01 / 0.05 (PreResNet-164 on CIFAR-10 / CIFAR-100), cyclical 0.05→0.001
  with c = 3 (PyramidNet), cosine cycles of 100 epochs (Shake-Shake),
  cyclical 10⁻³→10⁻⁵ with c = 1 epoch (all ImageNet models).
- **CIFAR results** (section 4.1, Table 1, mean ± sd over 3 runs): SWA starts
  at about 0.75 B of conventional training (one full budget for Shake-Shake
  and PyramidNet) and runs for 0.25, 0.5 or 0.75 B more. With the same total
  budget (1 B) it beats conventional SGD in every case: e.g. CIFAR-100
  PreResNet-164 78.49 → 79.77%, VGG-16 72.55 → 73.91%, WRN-28-10
  80.82 → 81.46%. More epochs help further (PreResNet-164: 80.35% at 1.5 B).
  Summary given: about +0.5 points on CIFAR-10 and +0.75–1.5 on CIFAR-100. A
  single SWA model matches or beats FGE ensembles of 6–12 networks on
  CIFAR-10; on CIFAR-100 it usually needs more than one budget to do so.
- **ImageNet results** (section 4.2, Table 2): from the pretrained
  torchvision models, 5 or 10 extra epochs of cyclical SWA give +0.6–0.9
  points top-1 (ResNet-50 76.15 → 76.97%, ResNet-152 78.31 → 78.94%,
  DenseNet-161 77.65 → 78.44% after 10 epochs); 5 epochs already give most
  of it.
- **Choice of rate** (section 4.3, Figure 6; PreResNet-164, CIFAR-100,
  starting at epoch 125 of a 150-epoch budget): constant rates
  10⁻¹, 5·10⁻², 10⁻², 10⁻³ and four cyclical pairs with c = 5 were compared.
  Larger constant rates make SWA converge faster; the best results usually
  come from a rate between the largest and smallest rate of the
  conventional annealing schedule.
- **Constant rate from scratch** (section 4.4, Figure 7; appendix A.2,
  Figure 9): WRN-28-10 on CIFAR-100 trained from random initialisation with
  a constant rate of 0.05 for 300 epochs; averaging the end-of-epoch weights
  from epoch 140 to 300 gives 81.7%, while the single snapshots stay near
  65%. Same idea for PreResNet-164 at constant 0.1, averaging after epoch
  200. The authors still recommend starting SWA from a conventionally
  pretrained model, because it converges faster and more stably.
- **Exponential moving average** (sections 1, 4): an exponentially decaying
  average used together with a decaying rate performed about the same as
  plain SGD at convergence.

## What it means for DECADE

Our case: IRENE trained with Adam at a constant 1e-4, batch 32, about
3.8·10⁴ steps (≈ 1.9 epochs, so ≈ 2·10⁴ steps per epoch), a checkpoint every
250 steps (≈ 1/80 epoch), all kept; the idea is to average the last
checkpoints after training, without retraining.

- **The mechanism matches our run in shape.** SWA with a constant rate is
  exactly "average equally the weights visited at a fixed rate" (section 3.2,
  Algorithm 1 with c = 1), and section 4.4 / A.2 show that this works even on
  a run that never used a decaying schedule. Averaging stored checkpoints
  after the fact is the same computation as the running mean of
  Algorithm 1, so no retraining is needed for the averaging itself.
- **But the conditions of the paper are not ours:**
  - only SGD (momentum 0.9) was used; Adam does not appear anywhere in the
    paper, so whether the result carries over to Adam at 1e-4 is not shown;
  - every run is far longer: averaging starts after hundreds of epochs (or
    after ≈ 0.75 of a converged budget) and spans tens of epochs; the
    shortest case is 5 extra epochs on an already fully trained ImageNet
    model (Table 2). Our whole run is 1.9 epochs and is not known to have
    converged;
  - the paper snapshots once per epoch (constant rate) or once per cycle; at
    that spacing our run would give about 2 snapshots. Averaging many
    snapshots taken within a fraction of an epoch is not studied;
  - in section 4.4 averaging begins well after the start (epoch 140 of 300),
    i.e. once the constant-rate run is oscillating around a good region; the
    paper gives no rule for choosing the start point beyond that example.
    For us this means choosing how many of the last checkpoints to average
    is not settled by the paper and would have to be checked on validation;
  - results are top-1 classification accuracy, not a probabilistic
    nowcasting score.
- **BatchNorm step.** If IRENE contains BatchNorm layers, the averaged model
  needs one forward pass over training data in training mode to recompute
  their running statistics before evaluation (section 3.2). The paper
  mentions this step only for batch normalisation. Checked in IRENE's code
  (15/12/2026, `convgru_ensemble/`, review of #117): it has no BatchNorm or other
  normalisation layer, so a mean of its weights needs no statistics
  recomputed (`docs/method.md`, *Choosing the model*).
- **What can be claimed with this source:** that equal-weight averaging of
  weights along a constant-rate trajectory improved generalisation of
  image classifiers trained with SGD (sections 4.1, 4.4); that it costs
  almost nothing (section 3.3); that BatchNorm statistics must be
  recomputed (section 3.2). Any gain for IRENE has to be measured on our
  validation set; this paper gives no number for our setting.

## Limits

- Image classification only (CIFAR-10/100, ImageNet); no regression,
  generative or spatio-temporal model, no recurrent network.
- SGD with momentum only; no adaptive optimiser (Adam or similar) is tested.
- All runs start averaging from a converged or near-converged model, or after
  many epochs of constant-rate training; no case with total training of the
  order of one or two epochs.
- Snapshot spacing (one per epoch, or one per cycle) is fixed by design; the
  effect of more frequent snapshots or of the number of averaged models is
  not studied.
- The explanation of why SWA helps (wide flat regions, Gaussian-like
  sampling around the optimum) is argued from 2-D slices, random rays and
  convex-case results (sections 3.4, 3.6), not proven for deep networks.
- Results are means of 3 runs; the plots in Figures 2–9 were not read for
  values.
