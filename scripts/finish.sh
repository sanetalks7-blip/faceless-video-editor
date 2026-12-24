#!/bin/zsh
# Final render of video 4 in one go: join (about 15 min) -> checks -> music -> small preview. Works offline.
cd "${0:A:h}" || exit 1
export PATH="$HOME/.local/bin:$PATH"
step(){ echo "\n== $1 ($(date +%H:%M))"; }
step "Joining the video, first time several minutes, later only changed parts"; caffeinate -i python3 scripts/final.py > output/final.log 2>&1 || { tail -20 output/final.log; echo "STOPPED: join failed"; exit 1; }
tail -2 output/final.log
python3 scripts/retime.py output/video_final.mp4 || { echo "STOPPED: closing frame gaps failed"; exit 1; }
step "Checking and adding music at the same time"
caffeinate -i python3 scripts/check_final.py output/video_final.mp4 > output/check1.log 2>&1 & c1=$!
caffeinate -i python3 scripts/music.py > output/music.log 2>&1 & m=$!
wait $m; rm_=$?; wait $c1; rc=$?
cat output/check1.log; tail -3 output/music.log
[ $rm_ -eq 0 ] && [ $rc -eq 0 ] || { echo "STOPPED: check or music failed"; exit 1; }
step "Checking the version with music and making the small preview"
caffeinate -i python3 scripts/check_final.py output/video_final_music.mp4 > output/check2.log 2>&1 & c2=$!
caffeinate -i ffmpeg -nostdin -v error -y -i output/video_final_music.mp4 -vf scale=640:-2 -c:v libx264 -b:v 105k -maxrate 300k -bufsize 900k -c:a aac -ac 1 -b:a 40k -movflags +faststart output/video_final_music_preview.mp4 & p=$!
wait $p; rp=$?; wait $c2; rc=$?
cat output/check2.log
[ $rp -eq 0 ] && [ $rc -eq 0 ] || { echo "STOPPED: check or preview failed"; exit 1; }
step "DONE: output/video_final_music.mp4"
