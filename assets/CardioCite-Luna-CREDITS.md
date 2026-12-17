# CardioCite | Follow the evidence

Product film for [CardioCite](https://github.com/SDM-TIB/CardioCite). Created with [Cinetic](https://github.com/Leonxlnx/cinetic) and Remotion. Keep these credits with the film.

## Interface and evidence

The project supplied the Luna portrait, CardioCite marks, cloud image, partner marks, banner and React research component. The scenes animate an illustrative question, answer and tool sequence using original source pages. Timing, search activity and interactions are staged for clarity. The opening uses the Tavus preview for Luna’s Miranda - Home replica. The call view uses a dedicated Tavus render with its original audio, staged alongside the graphical abstract. The two writing examples are illustrative. The comparison uses Luna’s JSON renderer. No patient footage or live conversation is included. For research use only.

Radosław Lenarczyk, Katja Zeppenfeld, Jacob Tfelt-Hansen et al. [Management of patients with an electrical storm or clustered ventricular arrhythmias](https://doi.org/10.1093/europace/euae049). Europace 26(4), 2024, euae049. © The Author(s) 2024. Published by Oxford University Press on behalf of the European Society of Cardiology. [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). The film uses rendered pages 2, 3 and 4, with zooms, overlays and paraphrased definitions. The authors and publisher have not verified the demonstration.

## Benchmark

[Recorded answer assessments](https://github.com/SDM-TIB/CardioCite/tree/main/visualisation/answer_correctness) cover 92 answerable formulations, including 65 complex and 27 non-complex. The heatmaps use the corresponding group sizes. These comparisons are exploratory. The evaluation is described in [evaluation](https://github.com/SDM-TIB/CardioCite/tree/main/evaluation). These results describe the study runs, not the current hosted model.

Inter by Rasmus Andersson is distributed under the [SIL Open Font License](https://github.com/rsms/inter/blob/master/LICENSE.txt). Icons by [Lucide](https://lucide.dev/license). Product and institutional marks remain with their respective owners.
## Sound
 
English narration generated with ElevenLabs, Alice voice. The voice-over is editorial narration and is separate from the simulated video call.

- Music: "Silver Lining" by Michael Ramir C. (https://mixkit.co/free-stock-music/discover/silver-lining-1191/). Licence: mixkit-music-free https://mixkit.co/license/#musicFree
- Sound: "Keyboard typing" (https://mixkit.co/free-sound-effects/keyboard/). Licence: mixkit-sfx https://mixkit.co/license/#sfxFree
- Sound: "Clear mouse clicks" (https://mixkit.co/free-sound-effects/click/). Licence: mixkit-sfx https://mixkit.co/license/#sfxFree
- Sound: "Paper quick slice" (https://mixkit.co/free-sound-effects/paper/). Licence: mixkit-sfx https://mixkit.co/license/#sfxFree

## Local deployment and reproduction

[Study build](https://github.com/SDM-TIB/CardioCite/blob/main/pipeline/README.md) and [local Qwen configuration](https://github.com/SDM-TIB/CardioCite/blob/main/app/README.md#local-qwen4). The recommended CardioCite Harness uses late interaction on page images with MaxSim scoring and Qwen4-35B-A3B. See the [late-interaction service](https://github.com/SDM-TIB/CardioCite/blob/main/app/README.md#late-interaction-search) for the example. A full rebuild requires authorized inputs, model access and GPU provisioning.

From the repository root, after the [local Qwen setup](https://github.com/SDM-TIB/CardioCite/blob/main/app/README.md#local-qwen4), run the open example on Linux with the image encoder on CPU and Qwen on GPU.

```sh
docker compose -f compose.yaml -f compose.study.yaml -f compose.example-gpu.yaml \
  -f compose.cpu-search.yaml -f compose.local.yaml up --build
```

This configuration requires sufficient RAM for the encoder and a CPU with efficient BF16 support.
