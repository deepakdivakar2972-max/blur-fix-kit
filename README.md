# Blur fix kit

Reduces soft focus on one person in locked-off 4K podcast footage and applies the matching grade. Runs on Mac and Windows. Footage stays on your computer and originals are never changed.

## Easiest way: ask Claude

Start a Claude Code session on your own computer (not a cloud session) in an empty folder and paste:

```
Clone https://github.com/deepakdivakar2972-max/blur-fix-kit (or pull the latest if I already have it). Read its README.md and use that kit to fix the blur in my footage.

I am on: [Windows or Mac]
Master camera: [file path]
Close-up camera: [file path]
Blurry person: [for example, the guest on the right]
Save the results in: [folder path]

Set up the kit if needed, and tell me what it will download before you start. Take a still from each camera and work out the guest and background boxes for my framing. First make only a 5-second Before / After for each camera and show me. Don't run the full video until I approve. Never change the originals, and don't upload the footage anywhere.
```

## What to automate

| Automate | A person decides | Never automate |
|---|---|---|
| Finding the guest in every frame | Which cameras and shots need it | Sending anything to the client |
| Blur fix and background softening | The guest box and the soften box | Overwriting or deleting originals |
| Grade, export and audio | Strength | Uploading client footage to AI services |
| Before / After video | Final approval at full screen | AI tools that redraw a face, without client approval |

## Run it by hand

Get the kit with `git clone https://github.com/deepakdivakar2972-max/blur-fix-kit.git`, or use **Code > Download ZIP** on GitHub.


1. **Set up once per computer**, from this folder.

   **Windows** (PowerShell). Needs 64-bit Python 3.11 to 3.14 and ffmpeg. Open a new window after installing them.

   ```powershell
   winget install Python.Python.3.12
   winget install Gyan.FFmpeg
   .\setup.bat
   ```

   Setup asks before it downloads about 280 MB: Python packages from pypi.org and the person-detection model `u2net_human_seg.onnx` from github.com/danielgatis/rembg.

   **Mac.** Needs ffmpeg and Apple's command line tools.

   ```bash
   bash setup.sh
   ```

   The commands below are for Mac. **On Windows, use `.\fix.bat` in place of `bash fix.sh`, and leave out `caffeinate -i`** (the kit keeps the PC awake itself). Example:

   ```powershell
   .\fix.bat "D:\Footage\MASTER.mp4" "D:\Footage\test.mp4" --lut grade_wide.cube --guest "2560,0,3840,2160" --soften "2720,10,3840,1322" --start 60 --dur 5 --compare
   ```

2. **Save a still** from the original camera file (not a WhatsApp copy) and read two boxes from it as `left,top,right,bottom` pixels: the guest and nobody else, and the background behind them down to where the sofa begins.

   ```bash
   ffmpeg -ss 60 -i "MASTER.mp4" -frames:v 1 still.png
   ```

3. **Test 5 seconds.** This also makes a Before / After file. These boxes are from one example shot, so change them for any other framing.

   ```bash
   bash fix.sh "MASTER.mp4" test.mp4 --lut grade_wide.cube --guest 2560,0,3840,2160 --soften 2720,10,3840,1322 --start 60 --dur 5 --compare
   ```

4. **Run the full file.** If it stops, run the same command again and it carries on.

   ```bash
   caffeinate -i bash fix.sh "MASTER.mp4" "MASTER_fixed.mp4" --lut grade_wide.cube --guest 2560,0,3840,2160 --soften 2720,10,3840,1322
   ```

   Close-up camera: `--lut grade_closeup.cube --guest 0,0,3840,2160`, with no `--soften`.

## Time and space

For 1 hour of 4K at 25 fps, per camera: about 8½ hours on an M4 Pro Mac (estimated from a short test), a file of about 40 GB, and 85 GB free while it runs. Windows speed depends on the PC. The 5-second test prints frames per second: hours = 25 / that number, per hour of footage. It uses the graphics card to find the person when it can. If memory runs low, add `--workers 3`.

Locking the edit first and fixing only the shots used is much faster.

## If the test looks wrong

- Crunchy or pixelated: `--strength 0.4`, or `0` for the gentlest.
- A second person looks over-sharp: shrink the guest box.
- A line in the background: move the bottom edge of the soften box.
- A bright dot that never moves: `--dead x,y`.
- Colours too strong: the LUTs are for the original flat footage. Leave out `--lut` on graded clips.
- Premiere master: `--prores` with a `.mov` output, about 330 GB an hour.

## Limits

It recovers mild blur only. Fast hand and arm smears stay. Tested on short clips from two locked-off cameras, not yet on a full hour, a moving camera or a second computer. **The Windows route was tested on a Mac, not on a real Windows PC yet**, so the first Windows editor should do only the 5-second test and report back. Check the start, middle and end, lip sync, and hair and hand edges before anything goes out, and tell the client if the background was softened.

`GUIDE.html` is the same guide as a page: download it and open it in a browser. Keep footage and exports in Drive, not in this repo.
