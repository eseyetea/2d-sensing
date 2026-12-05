# CLAUDE.md

This file gives Claude Code context for working in this repository.

## Project overview

This is a general package for taking data on 2D van der Waals samples with our BlueFors dilution refrigerator. 

## Goals

- Provide instrument classes and .yaml instantiation files for the instruments on our racks.
- Use the qcodes framework for taking and saving data while recording metadata about all instantiated instruments on the rack. 
- Certain common sweeps should be classed with dedicated data visualizers for live-updating and ease of plotting.
- Incorpate software compliance limits for all instrument outputs that prevents me from outputting incorrect values.


## Background / domain context

These are superconducting resonators and/or van der Waals material stacks with DC contacts and gates. Therefore, the instruments being controlled are microwave VNA's, SMU's, digital attenuators, phase shifters, etc.

## Environment

The conda environment is defined in env.yaml:

- Python with numpy, scipy, matplotlib
- QCoDeS (`qcodes`) for instrument control and data acquisition
- `qcodes-contrib-drivers` (installed via pip) for community instrument drivers

```bash
conda env create -f env.yaml     # first-time setup
conda activate 2d-sensing
conda env update -f env.yaml     # after editing env.yaml
```

## Conventions

- The coding style should be as simple as possible (I want to be able to understand and edit the code myself).
- Units should always be in SI.


## Rules for Claude

- Never edit or delete files without asking my permission.
- Never touch or change the code in BlueFTC. This is vendor-provided software that is copy-pasted into this package to make environment installation easier.

