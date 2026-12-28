# Where the signs come from

The person who signs in Naanum moves the way real signers moved. We read only the positions of their body, hands and face from open
recordings, and put those on a 3D person. No recording and no signer's face is in this repository or in the app.

| Dataset | What we took | By | Licence |
|---|---|---|---|
| [INCLUDE](https://zenodo.org/records/4010759) | 253 words, signed by deaf students | Sridhar, Ganesan, Kumar and Khapra, AI4Bharat, 2020 | CC BY 4.0 |
| [ISL-CSLTR](https://data.mendeley.com/datasets/kcmpdxky7p) | 73 words and 42 whole phrases | Elakkiya and Natarajan, 2021 | CC BY 4.0 |
| [Amrita SLR](https://data.mendeley.com/datasets/dtg9s785v8) | 20 words | Amrita Vishwa Vidyapeetham | CC BY 4.0 |
| [ISLAN](https://data.mendeley.com/datasets/rc349j45m5) | 25 letters (it has no J) and the numbers 1 to 10 | its authors on Mendeley Data | CC BY 4.0 |

Changes we made: positions only, one body for every signer, smoothed, trimmed, 15 pictures a second. The points were found with
[MediaPipe](https://github.com/google-ai-edge/mediapipe) (Apache 2.0).

The order of the signs follows lessons 9 and 10 of the Indian Sign Language course of the National Institute of Open Schooling (course 230).

## Who signs

The person is `Male_Adult_17` from [Microsoft Rocketbox](https://github.com/microsoft/Microsoft-Rocketbox) (MIT licence, Copyright (c) 2020 Microsoft), in the version for the web by
[rocketbox-threejs](https://github.com/ch-bas/rocketbox-threejs). `avatar.mjs` keeps the upper body, the bones we move and eight shapes of the face. `avatar_pictures.py` takes the
maker's name off the jacket and makes its black stripe blue, because hands are hard to see in front of black. The licence is in `naanum/static/person.txt`.

## How sure are we?

We compared four moments of every sign with its recording. That shows that our person moves like the signer. It doesn't show that
the sign is right for every region, or that a whole sentence reads well: **no deaf signer has checked them yet**. Anyone who uses Indian Sign
Language can do that at `/sign/check` in the app. Signs they call wrong go into `drop.json`, and are gone from the next version.

## Making them again

Put MediaPipe's `holistic_landmarker.task` in `signs/work/holistic.task`. Then run the steps in the order their first lines give, for example
`uv run --no-project --python 3.12 --with mediapipe python signs/points.py`. `letters.py` needs `mediapipe==0.10.21`. The downloads take about 6 GB in
`signs/work`, which git ignores. These are the scripts we used once, tidied by a program, not a polished tool.
