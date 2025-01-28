# Dresden traffic footage

Maximilian Bäumler and Matthias Lehmann, TU Dresden, ListDB RepOne and RepTwo (2023). Video-based observation was conducted within MOTUS. The reference trajectories were extracted by DataFromSky TrafficSurvey. The two samples show different intersections on different recordings.

- [RepOne, evaluation and demonstration](https://doi.org/10.25532/OPARA-229)
- [RepTwo, training](https://opara.zih.tu-dresden.de/items/4f813669-ac41-4f62-bae6-4e599d2af942)
- [Attribution–NonCommercial 4.0 International](https://creativecommons.org/licenses/by-nc/4.0/) applies to the source and derived samples. We trim, resize and re-encode the footage and annotate selected frames.

The publishers describe the trajectories as extracted without prior camera calibration. Distances estimated from vehicle length are approximate.

The default replay is the first 24 seconds of the ListDB priority-crossing excerpt, credited to Maximilian Bäumler, [ListDB drone videos: Road traffic accident and interaction with VRUs](https://doi.org/10.25532/OPARA-211), CC BY-NC 4.0. The grey vehicle moves progressively shorter distances on successive half-second frames from 3 to 5 seconds. It is an example of observed slowing. The physical severity estimate uses an assumed scale. The publisher's pedestrian interaction annotation is a separate, later event. This extra clip is used for demonstration only.

## Obtain the source clips

| Local clip | Publisher archive | Member filename | Transformation |
|---|---|---|---|
| `training.mp4` | [RepTwo sample ZIP](https://opara.zih.tu-dresden.de/server/api/core/bitstreams/adff0974-b6d1-4bc9-8130-7c5c21d7871f/content) | `20220602_100001_Koh_Dor_4W_d_1_1_org_sample.MP4` | First 32 s |
| `dresden.mp4` | [RepOne sample ZIP](https://opara.zih.tu-dresden.de/server/api/core/bitstreams/1db39c1f-7687-4005-92c1-e6b849ec34e3/content) | `20220802_101811_Tha_Fra_3W_d_1_1_org_sample.mp4` | First 32 s |
| `crossing.mp4` | [Interaction excerpts ZIP](https://opara.zih.tu-dresden.de/server/api/core/bitstreams/2ab7cc7e-8dd4-45bf-8123-bbaa54d0d10a/content) | `20221230_140556_Fic_Hec_4W_d_1_1_141030-141130_org.MP4` | First 24 s |

Each clip is resized to 960 × 540, audio removed, and encoded as H.264 at CRF 21 with the original cadence. Source CSV used to derive the event reference is `20220802_101811_Tha_Fra_3W_d_1_1_ann.csv` inside the RepOne sample archive. Train crop indices and evaluation frame indices refer to the 8 Hz sampler output using zero-based indexing. The original data collection is described by Bäumler, Lehmann and Prokop, *Generating representative test scenarios: The “Fuse for Representativity” (FUSE4Rep) process model to collect and analyse traffic observation data*, 27th ESV Conference (2023), paper 23-0122-O.
