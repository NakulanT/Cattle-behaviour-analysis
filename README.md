# Cattle Behaviour Analysis

Watch cattle on video, work out what each cow is doing (lying, standing or eating) and who it is, and show the trends on a web dashboard.

## The problem

Farmers usually track cattle behaviour by watching the herd or by fitting electronic tags. Watching takes a lot of time, and tags cost money and can break or fall off. Yet changes in how long a cow lies down, stands or eats are often the first sign that it is ill, lame or stressed.

This project uses ordinary camera footage instead. Two YOLOv8 models find each cow, label its behaviour, and identify it by a coloured, shaped sticker on its body. The results are saved as CSV files, and a dashboard turns them into daily, weekly and monthly views per cow.

## Features

- **Video upload and processing**: upload a video and the server analyses one frame per second in the background.
- **Behaviour detection**: a YOLOv8 model labels every cow in a frame as *lying down*, *standing* or *eating*.
- **Individual identification**: a second YOLOv8 model reads the sticker on each cow (for example "violet star" or "green heart"), giving 16 identifiable cows.
- **Zone selection**: drag four corners on a frame to mark an area such as the feeding trough. Any cow whose box touches that area is recorded as eating.
- **CSV results**: one row per analysed frame with each cow's behaviour, plus annotated frames you can browse in the UI.
- **Dashboard**: behaviour totals per cow, health alerts when lying, eating or standing time is outside the normal range, daily / weekly / monthly trends, feeding frequency, and monthly health-condition flags for each cow.
- **Offline analysis scripts**: a rule-based health report and helpers for K-means clustering of cows by average behaviour.

## How it works

```mermaid
flowchart TD
    A["Upload video (React /upload page)"] -->|"POST /zone_video"| B["Server saves the video"]
    B -->|"GET /zone_image"| C["5th frame, resized to 640x640"]
    C -->|"Drag 4 corners, POST /coordinates"| D["Background thread starts"]
    D --> E["Keep 1 frame per second, resize to 640x640"]
    E --> F["YOLOv8 behaviour model: lying / standing / eating"]
    F --> G["Crop each detected cow"]
    G --> H["YOLOv8 sticker model + class.json: which cow is it?"]
    H --> I{"Does the cow's box touch the zone?"}
    I -->|yes| J["Behaviour = Eating"]
    I -->|no| K["Keep the model's behaviour"]
    J --> L["Row per frame in outputs/YYYY_MM_DD.csv + annotated frame"]
    K --> L
    L -->|"GET /video_results"| M["Video results page"]
    N[("Daily behaviour CSVs: data/cattle_behavior_data")] --> O["Analytics: totals, averages, feeding frequency, health flags"]
    O -->|"JSON APIs"| P["React dashboard"]
```

Step by step, following the code in `server/`:

1. **Upload** - the React page `/upload` sends the video to `POST /zone_video`. The server stores it in a temporary folder and remembers its path.
2. **Draw the zone** - `GET /zone_image` returns the video's 5th frame (resized to 640x640) or a sample image if no video has been uploaded. In the browser you drag four points to outline a zone, for example the feeding area, and the corners are sent to `POST /coordinates`. This starts processing in a background thread. Sending a new zone stops the previous run.
3. **Frame extraction** - `process_video` in `server.py` reads the video with OpenCV and keeps one frame per second (frame number divisible by the FPS). Each frame is resized to 640x640.
4. **Behaviour model** - `detection/pipeline.py` runs the YOLOv8 behaviour model (confidence 0.45). Each box is labelled *Lying down*, *Standing* or *Eating*.
5. **Sticker identification** - every detected cow is cropped and passed to the YOLOv8 sticker model. If it finds several stickers, the one closest to the centre of the crop wins. `static/class.json` maps the sticker class to a name such as "navy blue star". A cow without a readable sticker is reported as "Unknown".
6. **Zone logic** - `detection/zone.py` checks whether any corner of the cow's box lies inside the drawn quadrilateral (using Shapely). If it does, the behaviour is recorded as *Eating*. Otherwise the model's label is kept.
7. **CSV storage** - for each analysed frame, one row is written to `server/outputs/YYYY_MM_DD.csv`. There is a `frameNumber` column and one column per sticker. Each cell holds `(behaviour, camera field)`, or `('nan', 'Out of field')` if that cow was not seen. An annotated copy of the frame is saved (behaviour boxes plus the zone outline), and `GET /video_results` returns everything processed so far.
8. **Analytics** - the dashboard APIs read daily summary files in `server/data/cattle_behavior_data/`. There is one `YYYY-MM-DD.csv` per day, with one row per cow per 15-minute interval: lying, standing, eating and not-recognised minutes, plus temperature, weather and camera field. From these the server works out:
   - total time per behaviour per cow for a day (`/get_cattle_behavior`)
   - health alerts for cows whose lying, eating or standing hours fall outside set ranges, for example lying less than 8 or more than 12 hours a day (`/cow_behavior`)
   - per-cow trends and averages for the last 7 days, 4 weeks or 12 months (`/cow/<cow_id>`)
   - feeding frequency, which is the number of 15-minute intervals with any eating, per cow per day (`/feedingFrequency`)
   - monthly flags for possible anorexia, anxiety, lameness, postpartum fatigue, weakness and heat stress, based on daily eating, lying and standing hours (`/cow_all_data/<cow_id>`)
9. **Dashboard** - the React app (`client/`) shows these as data grids, pie, bar, line and area charts, a calendar heatmap and a radar chart, with a per-cow page for each animal.

## Tech stack

| Part | Tools |
| --- | --- |
| Detection | Ultralytics YOLOv8, PyTorch, OpenCV, Shapely |
| API server | Python, Flask, Flask-CORS |
| Data and analytics | pandas, NumPy, matplotlib, scikit-learn (clustering script) |
| Dashboard | React 18, Vite 5, Tailwind CSS, MUI (Material UI, MUI X Data Grid), Recharts, ApexCharts, axios, React Router |
| Storage | CSV files |

## Project structure

```
Cattle-behaviour-analysis/
├── client/                      # React + Vite dashboard
│   ├── src/
│   │   ├── components/          # charts, data grid, navbar, video upload, zone drawing
│   │   ├── pages/               # Dashboard1, CowDetailPage, CowInfoPage1, Video, VideoResults, Sample
│   │   ├── config.js            # API base URL (from VITE_API_BASE_URL)
│   │   ├── App.jsx              # routes
│   │   └── main.jsx
│   ├── .env.example
│   └── package.json
├── server/                      # Flask API and detection pipeline
│   ├── server.py                # API entry point (python server.py)
│   ├── config.py                # paths, model locations and Flask settings (env overridable)
│   ├── detection/
│   │   ├── pipeline.py          # YOLOv8 behaviour + sticker models, per-frame processing
│   │   └── zone.py              # is a box inside the drawn zone?
│   ├── analytics/
│   │   ├── behavior.py          # load daily CSVs, feeding frequency, health filters
│   │   ├── calculation.py       # per-cow totals per day
│   │   ├── health_report.py     # rule-based health report (script)
│   │   └── cluster.py           # K-means helpers on per-cow averages (script)
│   ├── scripts/
│   │   ├── generate_sample_data.py  # synthetic daily CSVs for the dashboard
│   │   ├── detect_image.py      # run both models on the sample image
│   │   └── detect_video.py      # run both models on the sample video
│   ├── legacy/                  # earlier server-rendered Flask app (Jinja templates)
│   ├── data/
│   │   ├── db/                  # small frame-level sample logs (used by /get_csv_data)
│   │   └── cattle_behavior_data/    # daily CSVs (not in git: download or generate)
│   ├── models/                  # YOLOv8 weights (behaviour_detection_model.pt)
│   ├── samples/                 # sampleVideo.mp4
│   ├── static/                  # class.json (sticker -> cow name), sampleImage.png
│   ├── requirements.txt
│   └── .env.example
├── LICENSE
└── README.md
```

## Setup and running

### Requirements

- Python 3.10 or newer, with a version that PyTorch supports
- Node.js 18 or newer and npm

### 1. Models, sample video and data

The model weights and the sample video are included in the repository:

| File | Location | Used by |
| --- | --- | --- |
| `behaviour_detection_model.pt` | `server/models/` | behaviour model for `legacy/app.py` and `scripts/` |
| `sampleVideo.mp4` | `server/samples/` | `scripts/detect_video.py`, or upload it on the `/upload` page |

The API server (`server.py`) also expects two more weight files in `server/models/`: `newly_trained_behaviour.pt` (its behaviour model) and `shape_detection_model.pt` (the sticker identification model, used by every entry point). These files are not in the repository yet. Add them to `server/models/`, or point `BEHAVIOUR_MODEL_PATH` and `SHAPE_MODEL_PATH` at your own weights.

The dashboard reads daily behaviour CSVs from `server/data/cattle_behavior_data/`, which is not stored in git. Download `cattle_behavior_data.zip` from the [Releases page](https://github.com/NakulanT/Cattle-behaviour-analysis/releases) and unzip it into `server/data/`. The data is synthetic, so you can also create a fresh set yourself (random values, about 1,100 files):

```bash
cd server
python scripts/generate_sample_data.py
```

If you keep the files somewhere else, point to them with the environment variables below.

### 2. Start the server

```bash
cd server
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # optional, defaults work out of the box
python server.py                 # http://127.0.0.1:5000
```

### 3. Start the dashboard

```bash
cd client
npm install
cp .env.example .env             # optional, sets the API URL
npm run dev                      # http://localhost:5173
```

Open the dashboard, pick a date that exists in the data (the sample data covers September 2021 to September 2024, and the dashboard opens on 2022-09-15), or go to **Upload** to process a video.

### Other entry points (run from `server/`)

```bash
python -m legacy.app                    # earlier Jinja-template version of the app
python -m analytics.health_report       # print daily / weekly / monthly health reports
python -m analytics.cluster             # print average behaviour per cow
python scripts/detect_image.py          # run both models on static/sampleImage.png
python scripts/detect_video.py          # run both models on samples/sampleVideo.mp4
```

### Environment variables

Server (`server/.env`, all optional). Relative paths are resolved from `server/`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `FLASK_HOST` | `127.0.0.1` | host the API listens on |
| `FLASK_PORT` | `5000` | port the API listens on |
| `FLASK_DEBUG` | `true` | Flask debug mode (set to `false` outside local development) |
| `MODELS_DIR` | `models` | folder holding the model weights |
| `BEHAVIOUR_MODEL_PATH` | `models/newly_trained_behaviour.pt` | behaviour model for `server.py` |
| `LEGACY_BEHAVIOUR_MODEL_PATH` | `models/behaviour_detection_model.pt` | behaviour model for `legacy/app.py` and `scripts/` |
| `SHAPE_MODEL_PATH` | `models/shape_detection_model.pt` | sticker identification model |
| `DATA_DIR` | `data/cattle_behavior_data` | daily behaviour CSVs read by the dashboard APIs |
| `FRAME_DB_DIR` | `data/db` | frame-level sample logs for `/get_csv_data` |
| `OUTPUT_DIR` | `outputs` | where video processing writes its CSV results |
| `SAMPLE_VIDEO_PATH` | `samples/sampleVideo.mp4` | video used by `scripts/detect_video.py` |
| `CAMERA_FIELD` | `Field A` | camera / field name stored with each detection |

Client (`client/.env`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://127.0.0.1:5000` | base URL of the Flask API |

## API endpoints

All endpoints are in `server/server.py`. Dates use `YYYY-MM-DD`.

| Method | Path | What it does |
| --- | --- | --- |
| POST | `/zone_video` | Upload a video (form field `video`) to be processed |
| GET | `/zone_image` | URL of the uploaded video's 5th frame (640x640), or the sample image, for drawing the zone |
| POST | `/coordinates` | Save the zone (`topLeft`, `topRight`, `bottomLeft`, `bottomRight`, each `{x, y}`) and start processing the uploaded video |
| GET | `/video_results` | Results so far: for each processed frame, the CSV row and the annotated frame URL |
| GET | `/cache/<filename>` | Serve an annotated frame or other cached image |
| POST | `/process` | Run detection on a single image (form field `file`). Expects a zone to have been set first |
| GET | `/get_cattle_behavior?date=` | Total lying, standing, eating and not-recognised minutes per cow for one day, plus its most frequent camera field |
| GET | `/cow_behavior?date=&period=` | Cows outside the normal range for lying, eating and standing time. `period` is `daily`, `weekly` or `monthly`; `one` returns plain per-cow totals for the date |
| GET | `/cow/<cow_id>?date=&period=` | One cow's trend (last 7 days, 4 weeks or 12 months), its averages and the selected day's totals |
| GET | `/cow_all_data/<cow_id>?end_date=YYYY-MM` | Monthly health-condition flags for the 12 months up to `end_date` |
| GET, POST | `/feedingFrequency?date=&period=&cow_id=` | Feeding frequency per day for a cow over the chosen period |
| GET | `/get_csv_data` | Latest frame-level sample log from `data/db` |
| GET | `/stream` | Server-sent events feeding the "Detection Status" card (simulated numbers) |

## Limitations

- **The dashboard runs on synthetic data.** The analytics read daily summary CSVs. Those files come from `scripts/generate_sample_data.py` (random values for 10 cows). The video pipeline writes a different, per-frame CSV, and no step turns those results into daily summaries yet.
- **Two model files are missing.** `newly_trained_behaviour.pt` and `shape_detection_model.pt` are not in the repository, and the server cannot start without them.
- **One video at a time.** The uploaded video, zone and results live in memory on the server, uploads go to a temporary folder, and everything is lost when the server restarts.
- **Simple zone rule.** Any cow whose box touches the zone is counted as eating, whatever the behaviour model said.
- **Identification depends on stickers.** A cow is only identified if its sticker is visible and recognised. Otherwise it is "Unknown" and is not written to the results CSV.
- **Placeholder widgets.** The "Detection Status" counter (`/stream`) and some dashboard charts (the behaviour scatter chart and one pie chart) show fixed or random demo values.
- **Not production-ready.** There is no authentication, CORS is open to all origins, the Flask development server runs with debug on by default, and there are no automated tests.

## Contributors

- Nakulan T ([@NakulanT](https://github.com/NakulanT))
- Shyam T.R ([@TRshyam](https://github.com/TRshyam))

## License

[MIT](LICENSE)
