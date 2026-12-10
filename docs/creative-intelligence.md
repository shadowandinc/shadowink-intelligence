# Creative Intelligence v0.1

Run python creative_engine.py to export bilingual storyboard drafts. Verified catalog records are required. Each storyboard has three four-second scenes, overlay copy, narration text, caption and destination.

For a silent static artwork preview, install FFmpeg with libx264 and run:
`python creative_engine.py --artwork path/to/owned.png --output output/preview.mp4`

Preview is 1080x1920, 30 fps, 12 seconds. It preserves artwork proportions with black padding. It does not yet render text overlays, narration, music or animated scenes. Only supply artwork you own or are authorized to use. No network calls, automatic publishing or paid services. Tests mock FFmpeg; real encoding requires a separate integration test.
