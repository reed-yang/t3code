#!/bin/zsh
# Usage: run-prove.sh <name>; runs scenarios:prove from the head worktree, no upload.
SCR=$RT
cd ~/Documents/t3code/.repos/t3-proof-48498 || exit 9
env -u T3CODE_THREAD_ID -u T3CODE_DESKTOP_HOST_SCOPE -u T3CODE_CLI_PATH -u T3CODE_HOME \
  HOME=$SCR VP_HOME=~/.local/share/vite-plus npm_config_store_dir=~/Library/pnpm/store \
  PLAYWRIGHT_BROWSERS_PATH=~/Library/Caches/ms-playwright E2E_TELEMETRY_DISABLED=1 \
  PATH=~/.local/share/vite-plus/bin:$PATH \
  node scripts/prove-scenario.ts scripts/scenarios/fork-of-moved-thread-stays-here.e2e.ts --base 32b4ca1e3f476092fdc2a643d297d5a57297af18 > $SCR/$1.log 2>&1 &
echo $! > $SCR/$1.pid
wait $!
echo "prove exit=$?" >> $SCR/$1.log
