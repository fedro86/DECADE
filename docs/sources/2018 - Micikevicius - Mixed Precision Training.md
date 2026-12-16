# Mixed Precision Training

- **Authors, year, venue:** P. Micikevicius, S. Narang, J. Alben, G. Diamos,
  E. Elsen, D. Garcia, B. Ginsburg, M. Houston, O. Kuchaiev, G. Venkatesh,
  H. Wu (NVIDIA and Baidu Research), 2018, ICLR 2018 (conference paper)
- **Link:** arXiv 1710.03740 (v3, 15/2/2018),
  [10.48550/arXiv.1710.03740](https://doi.org/10.48550/arXiv.1710.03740)
- **Access:** open (arXiv)
- **Read:** full text (12 pages: sections 1–5, Tables 1–3, figure captions,
  references). Figures 2a, 4 and 5 are curves without numbers in the text;
  only their captions and the text describing them were read.

## What it is

A recipe for training neural networks with weights, activations and
gradients stored in IEEE half precision (FP16) while keeping the accuracy of
single-precision (FP32) training, with no change to the model or to its
hyper-parameters. FP16 has a much narrower range than FP32, so small values
become zero; the paper adds three techniques to avoid that (section 3):

1. **FP32 master copy of the weights** (section 3.1). The optimiser updates
   an FP32 copy; each iteration rounds it to FP16 for the forward and
   backward passes. Two reasons are given: updates (gradient × learning rate)
   below 2⁻²⁴ vanish in FP16, and an update more than about 2048 times
   smaller than its weight is lost when added to it in FP16.
2. **Loss scaling** (section 3.2). The loss is multiplied by a factor before
   back-propagation, so that by the chain rule all gradients move up into
   the range FP16 can hold; the weight gradients are divided by the same
   factor before the update (and before clipping or weight decay, so those
   hyper-parameters stay the same). A constant factor (8 to 32,768 in their
   runs) is enough; its product with the largest gradient must stay below
   65,504, the FP16 maximum. Overflows give Inf/NaN in the gradients; the
   paper suggests skipping that update, and leaves an automatic (dynamic)
   choice of the factor to future work (section 5).
3. **FP32 accumulation** (section 3.3). Dot products multiply FP16 inputs but
   add the partial products into FP32, then store the result in FP16; large
   reductions (batch-norm statistics, softmax) are computed in FP32.
   Point-wise operations can use either, since they are limited by memory
   bandwidth.

## Numbers we use

- **Accuracy against FP32** (section 4; FP32 baseline on Maxwell or Pascal
  GPUs, mixed precision on Volta V100 with Tensor Cores):
  - image classification, ILSVRC12 top-1 (Table 1): six CNNs (AlexNet to
    ResNet-50), mixed precision equal or slightly higher (e.g. ResNet-50
    75.92% → 76.04%); no loss scaling needed;
  - object detection, Pascal VOC 2007 mAP (Table 2): Faster R-CNN 69.1% FP32,
    68.6% without and 69.7% with loss scaling; Multibox SSD 76.9% FP32,
    diverges without loss scaling, 77.1% with a factor of 8;
  - speech recognition (section 4.3, Table 3): DeepSpeech 2 with three
    **GRU** recurrent layers (about 115 million parameters, English; 215
    million, Mandarin), 20 epochs, same hyper-parameters. Character error
    rate 2.20 → 1.99 (English) and 15.82 → 15.01 (Mandarin). These runs are
    "pseudo FP16" (FP16 storage only, on Maxwell GPUs, emulating Volta
    arithmetic; section 4). The authors read the 5–10% gain as a possible
    regularising effect, without testing it;
  - machine translation (section 4.4, Figure 4): 3- and 5-layer LSTM
    encoder-decoders; with loss scaling they match FP32, without it slightly
    worse (no number given);
  - language modelling (section 4.5, Figure 5): bigLSTM; without loss scaling
    FP16 diverges after 300K iterations, a factor of 128 matches FP32;
  - DCGAN faces (section 4.6, Figure 6): judged only by eye, comparable; no
    loss scaling needed.
- **Why the master copy matters** (section 3.1, Figure 2): in the Mandarin
  model about 5% of the weight gradients are below 2⁻²⁴; updating FP16
  weights directly gave an 80% relative accuracy loss.
- **Speed** (sections 1 and 5): the paper gives no time for training a whole
  network. It only says that FP16 arithmetic throughput on GPUs of the time
  is 2× to 8× that of FP32 (section 1), and that single operations
  benchmarked with DeepBench on Volta run 2–6× faster when limited by memory
  or arithmetic bandwidth, less when limited by latency (section 5). Whole
  network speed-ups are said to depend on library and framework support and
  left to future work.
- **Memory** (section 3.1 and abstract): the FP32 master copy adds 50% to the
  memory of the weights, but activations dominate training memory and are
  stored in FP16, so total training memory is "roughly halved". This is a
  reasoning, not a measured table.

## What it means for DECADE

- The paper supports the idea that mixed precision can train convolutional
  and recurrent networks (including GRU layers) to FP32 accuracy without
  retuning, provided the three techniques are used; for some networks loss
  scaling is essential (SSD, bigLSTM).
- It does not test a convolutional GRU, an ensemble, a CRPS-type loss or a
  precipitation (regression on images) task, so it cannot tell us that IRENE
  keeps its skill in mixed precision: that would need a run compared with
  FP32 on our validation scores.
- It gives no whole-training speed-up we could apply: the 2–8× and 2–6×
  figures are for arithmetic throughput and single operations on 2017 GPUs.
  Whether mixed precision gives IRENE more optimiser steps in a fixed time
  has to be measured on the 4090. DECADE already measured `bf16-mixed`
  (not FP16) on fake data: faster only at 2 members and batch 16–32, slower
  and with more memory at 10 members ([usage.md](../usage.md), *IRENE
  training cost on the workstation (T9)*; [method.md](../method.md),
  *Training cost on the 4090 (T9)*). The paper's "roughly halved" memory did
  not appear there.

## Limits

- It is about **FP16 with loss scaling** on GPUs of 2017 (Maxwell, Pascal,
  Volta V100) and early framework versions (Caffe, PyTorch, TensorFlow). It
  does not cover **bf16**, nor the **RTX 4090**, nor current automatic mixed
  precision tools.
- Baseline and mixed-precision runs used different GPUs, and the speech runs
  only emulated FP16 arithmetic, so the paper has no like-for-like timing.
- Accuracy is shown on single runs; the translation section itself notes a
  visible spread between repeated FP32 runs.
- Any speed-up or accuracy effect on our model must be measured.
