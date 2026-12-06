#!/bin/bash
input=$(cat)

MODEL=$(echo "$input" | jq -r '.model.display_name')
DIR=$(echo "$input" | jq -r '.workspace.current_dir')
COST=$(echo "$input" | jq -r '.cost.total_cost_usd // 0')
PCT=$(echo "$input" | jq -r '.context_window.used_percentage // 0' | cut -d. -f1)
DURATION_MS=$(echo "$input" | jq -r '.cost.total_duration_ms // 0')
ACTIVE_MS=$(echo "$input" | jq -r '.cost.total_api_duration_ms // 0')
SESSION=$(echo "$input" | jq -r '.session_id // ""')
# session-summary.sh が参照するスナップショットを保存します
[ -n "$SESSION" ] && mkdir -p "$HOME/.claude/session-stats" && echo "$input" > "$HOME/.claude/session-stats/$SESSION.json"
EFFORT=$(echo "$input" | jq -r '.effort.level // "?"')
IN_TOK=$(echo "$input" | jq -r '.context_window.current_usage.input_tokens // empty')
CW_TOK=$(echo "$input" | jq -r '.context_window.current_usage.cache_creation_input_tokens // empty')
CR_TOK=$(echo "$input" | jq -r '.context_window.current_usage.cache_read_input_tokens // empty')
OUT_TOK=$(echo "$input" | jq -r '.context_window.current_usage.output_tokens // empty')
# context_window の値は直近のリクエスト分なので、セッション累計はトランスクリプトから集計します
TRANSCRIPT=$(echo "$input" | jq -r '.transcript_path // empty')
if [ -n "$TRANSCRIPT" ] && [ -f "$TRANSCRIPT" ]; then
  T_TOTAL=$(jq -rs '
    [.[] | select(.type == "assistant" and .message.usage != null)]
    | group_by(.message.id) | map(.[-1].message.usage)
    | [ (map(.input_tokens // 0) | add // 0),
        (map(.cache_creation_input_tokens // 0) | add // 0),
        (map(.cache_read_input_tokens // 0) | add // 0),
        (map(.output_tokens // 0) | add // 0) ] | map(tostring) | join(" ")' "$TRANSCRIPT" 2>/dev/null)
  if [ -n "$T_TOTAL" ]; then set -- $T_TOTAL; IN_TOK=$1; CW_TOK=$2; CR_TOK=$3; OUT_TOK=$4; fi
fi
FIVE_H=$(echo "$input" | jq -r '.rate_limits.five_hour.used_percentage // empty' | cut -d. -f1)
SEVEN_D=$(echo "$input" | jq -r '.rate_limits.seven_day.used_percentage // empty' | cut -d. -f1)
FIVE_H_RESET=$(echo "$input" | jq -r '.rate_limits.five_hour.resets_at // empty')

CYAN='\033[36m'; GREEN='\033[32m'; YELLOW='\033[33m'; RED='\033[31m'; RESET='\033[0m'; PURPLE='\033[95m'

# コンテキスト使用状況に基づいてバーの色を選択します
if [ "$PCT" -ge 90 ]; then BAR_COLOR="$RED"
elif [ "$PCT" -ge 70 ]; then BAR_COLOR="$YELLOW"
else BAR_COLOR="$GREEN"; fi

FILLED=$((PCT / 10)); EMPTY=$((10 - FILLED))
printf -v FILL "%${FILLED}s"; printf -v PAD "%${EMPTY}s"
BAR="${FILL// /█}${PAD// /░}"

MINS=$((ACTIVE_MS / 60000)); SECS=$(((ACTIVE_MS % 60000) / 1000))
START_TIME=$(date -r $(($(date +%s) - DURATION_MS / 1000)) '+%m/%d %H:%M')

# 1000以上は 1.2K のように小数点第一位まで表示します
fmt_tok() {
  if [ "$1" -ge 1000000 ]; then
    local t=$((($1 + 50000) / 100000)); printf '%d.%dM' $((t / 10)) $((t % 10))
  elif [ "$1" -ge 1000 ]; then
    local t=$((($1 + 50) / 100)); printf '%d.%dK' $((t / 10)) $((t % 10))
  else
    printf '%s' "$1"
  fi
}

# トークン数は値があるときだけ表示します
TOKENS=""
[ -n "$IN_TOK" ] && [ -n "$CW_TOK" ] && [ -n "$CR_TOK" ] && [ -n "$OUT_TOK" ] &&
  TOKENS="|Tokens in:$(fmt_tok "$IN_TOK") out:$(fmt_tok "$OUT_TOK") cacheR:$(fmt_tok "$CR_TOK") cacheW:$(fmt_tok "$CW_TOK")"
# 5時間枠の次のリセット時刻(resets_at はエポック秒)
RESET_AT=""
[ -n "$FIVE_H_RESET" ] && RESET_AT="|🔄$(date -r "$FIVE_H_RESET" '+%H:%M')"

# 使用率の色を選択します(基準はコンテキストウィンドウと同じ)
pct_color() {
  if [ "$1" -ge 90 ]; then printf '%s' "$RED"
  elif [ "$1" -ge 70 ]; then printf '%s' "$YELLOW"
  else printf '%s' "$GREEN"; fi
}
FIVE_H_COLOR="$RESET"; [ -n "$FIVE_H" ] && FIVE_H_COLOR=$(pct_color "$FIVE_H")
SEVEN_D_COLOR="$RESET"; [ -n "$SEVEN_D" ] && SEVEN_D_COLOR=$(pct_color "$SEVEN_D")
RATE="|⌛️5h:${FIVE_H_COLOR}${FIVE_H:-?}%${RESET} 1w:${SEVEN_D_COLOR}${SEVEN_D:-?}%${RESET}"

BRANCH=""
git rev-parse --git-dir > /dev/null 2>&1 && BRANCH="|🌿 $(git branch --show-current 2>/dev/null)"

COST_FMT=$(printf '$%.2f' "$COST")
echo -e "${CYAN}[$MODEL] effort:${EFFORT}${RESET} 📁${DIR##*/}$BRANCH|SessionID:${PURPLE}${SESSION}${RESET}|Start:${START_TIME}|${YELLOW}💰${COST_FMT}${RESET}|⏱️${MINS}m${SECS}s"
echo -e "Context Window${BAR_COLOR}${BAR}${RESET}${PCT}%${TOKENS}${RATE}${RESET_AT}"
