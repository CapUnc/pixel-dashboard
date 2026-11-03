# Alert review: plan to fix Matt's notes

Status: **plan only, waiting for Matt's OK.** Nothing is changed yet.

Source: the review page (https://claude.ai/artifact/JMNGE3bH4WayYF9Q58kBcY), read 2026-11-02.

- **Notes:** 20 alerts have notes.
- **Approved:** 1, the Kick return TD.
- **Not reviewed yet:** the other 25 (listed at the end).

Several notes say "same for all of these", so the fixes reach more alerts than the 20.

**How each fix is checked:**

1. A contact sheet of the key frames. Animations are drawn in code, so every fix can be checked frame by frame before anyone watches it.
2. `check.py` stays green, and every alert stays within the GIF budget (about 120 frames and 25 KB).
3. The review page is republished. Every changed alert drops back into **To review**, marked "changed since you approved it" if it had been approved, so Matt re-checks each one.
4. One commit per group below. All of it reaches the board when Phase 1 goes live.

## 1. Shared pieces first (each fixes several alerts)

### 1a. The upright kicked ball (all field goals, extra point, blocked kick)

> "the ball needs to be straight up and down instead of sideways"

- **Cause:** `kick()` uses the passing ball (`football()`), which lies sideways and spirals.
- **Fix:** a new `kicked_ball(d, x, y, scale)`. It's a tall ellipse (about 4 × 7 px close up, shrinking as it flies away) with a short vertical lace, straight up and down as asked, with no tumble.
- **Used by:** every kick outcome and the blocked kick. Passes keep the sideways ball.

### 1b. A real diving defender (blocked kick)

> "the defender kinda looks like a blob and not a diving defender"

- **Cause:** the blocker reuses `DIVE`, a 6-px-tall laid-out tackler meant for a side view. From behind the kicker it reads as a blob.
- **Fix:** a new hand-drawn sprite, `BLOCKER_DIVE`, about 26 × 14 px:
  - the body slanted upward
  - arms stretched ahead and up, hands open (the ones that touch the ball)
  - helmet with facemask, a jersey number, and legs trailing behind
- It gets the same black outline and shading as the other players, and is drawn in the blocking team's colour.

### 1c. The pass-play scene with a run-in (Receiving TD, Pick six, Interception)

> Receiving TD: "Show the WR and DB running a bit longer from the left side before the ball comes into play"
>
> Pick six: "Can be the exact same as the receiving TD, except the defender catches and runs"
>
> Turnover: "the same as the int for TD except not showing the return portion"

- **Cause:** the Receiving TD starts with the receiver already at the goal line. The pick six and interception still use the old opening with the quarterback.
- **Fix:** one shared scene with one opening:
  1. **Run-in** (new, about 1 s): the receiver and the cornerback come in from the left edge running stride for stride, the cornerback a step behind, with the deep end zone ahead.
  2. **The ball arrives** from the top left, as now.
  3. **The ending differs:**
     - **Receiving TD:** as now. He catches it in the end zone, the cornerback dives forward at his heels, then the beat and the card.
     - **Pick six:** the cornerback cuts in front, catches it, plants and turns, and sprints back to the left past the stopped receiver. A quick cut follows him across the left goal line, as in today's return, then PICK SIX.
     - **Interception:** the same catch and turn, then two steps and he goes down to one knee holding the ball (no return), then INTERCEPTION and the player.
- **No quarterback** in any of them. All three move to the new GIF format with the card. They're identical until the ball arrives, so you can't tell which it is.

### 1d. The hoop and backboard (Basketball win, Milestone, Big run)

> "I'd like to see more of the hoop and backboard... The hoop shouldn't be dangling below the backboard... Basketball looks perfect though. Same for the rest of the basketball ones"

- **Cause:** the close-up crops the backboard to a white strip at the top, and the rim hangs from a long grey bracket well below it.
- **Fix:** redraw the close-up as a real basket seen from the front:
  - **Backboard:** the whole board is visible, rows 3 to about 30, full width. It has a dark edge and the shooter's square in red, centred above the rim.
  - **Rim:** mounted on the lower part of the board with a short bracket, the board showing just below it, as on a real hoop.
  - **Net:** hangs from the rim to about row 50, tapering, with the bulge and snap kept.
  - **The ball stays exactly as it is** (same size and seams), and still drops cleanly through.
- **Used by:** the one shared close-up, so the win, milestone and big run all change together.

### 1e. One opening for every soccer card (Yellow, Red, Second yellow)

> "Make all the card ones the exact same so the viewer doesn't know what's about to happen. Have the player standing there in team colors, have the ref walk up to him, and put a card out of his pocket and have it be the red or yellow."

- **Cause:** today it's the referee alone, already holding the card up.
- **Fix:** one scene for all three:
  1. **The player** stands on the grass on the left, side-on, in his team's colours.
  2. **The referee** (in black) walks in from the right and stops in front of him.
  3. **The reach:** a hand goes to his back pocket and comes up with the card hidden, a dark rectangle edge-on.
  4. **The reveal:** his arm goes straight up and the card turns face on in **yellow** or **red**.
     - **Second yellow:** yellow first, then the red follows in his other hand.
  5. **The card:** YELLOW CARD, RED CARD or 2ND YELLOW, plus the player.
- **New sprites:** the referee walking, and the referee reaching and raising (side-on, black kit, about 22 px tall like the players). The player reuses the soccer field player.

### 1f. The hockey goalie's glove (every hockey goal)

> "What is that white square that appears near the puck as it's going in? Looks odd. It's on every hockey goal"

- **What it is:** the goalie's catching glove, drawn as a plain white box that pops up beside the puck ("a moment too late").
- **Fix:** a proper glove on his arm:
  - an arm coming out of his side
  - a mitt shape (about 6 × 6 px) in the goalie's second team colour with a dark outline and a lighter pocket
  - rising as the puck goes past
- **Applies to:** all five hockey goal alerts.
- **If the Gemini goalie** (in progress, needs the billing fixed) is chosen, the glove is drawn to match it.

## 2. Football

**Rushing TD**

> "Don't include the 'trucked' text... shorter... The runner pauses when getting close to the defender, and also pauses after the defender is flying away. The running can just keep running"

- **Cause:** the approach eases to a stop at the hit, the hit holds him nearly still, and the finish starts slow. The flashing "TRUCKED!" banner sits on top.
- **Fix:**
  - The runner moves at one steady speed from the left edge through the defender and on into the end zone, with no slowdown.
  - The contact is a 2-frame shoulder dip and a shake.
  - The defender is shoved off the top-right corner as now.
  - "TRUCKED!" goes.
  - **Length:** about 3 s of action instead of 5.6, then the card.

**Fumble**

> "the defender needs to run from the right side to tackle instead of just standing there"

- **Fix:**
  1. The defender runs in from the right edge (facing left) as the ball carrier comes from the left, and they meet at the same spot as now.
  2. The hit pops the ball loose.
  3. **Unchanged:** the dive onto the ball and the pop-up with arms raised, which you liked.

**Field goal hits crossbar**

> "It doesn't look like it hit the cross bar. It should bounce. This can be the animation for the field goal is short though"

- **Fix:**
  - **Short:** today's crossbar animation becomes the "short" one (fixed below).
  - **New crossbar:** the ball rises straight at the bar and meets it dead centre. A yellow "doink" flash on the bar, the bar flashes white for a frame, then the ball bounces back up and toward us (growing slightly) and drops in front. NO GOOD, HIT CROSSBAR.

**Field goal short**

> "the ball needs to land on the ground in front of the goal post"

- **Fix (built from today's crossbar arc):**
  1. The ball rises, runs out of height below the bar, and falls.
  2. It lands on the grass in front of the base post (rows about 42 to 44, small as it's far away) with one small bounce.
  3. It rolls to a stop.

**Field goal missed, no reason**

> "For 'no reason' it can clearly miss. Use the same animation for wide left."

- **Fix:** "no reason" plays exactly the wide-left animation.

**Blocked kick**

> "This needs to be longer. The ball needs to look like it's going in like the field goal made. And right at the last second the defender dives in."

- **Fix:**
  - **Longer flight:** every kick's flight grows from 32 to 40 frames (about 3 s), so all kicks still start identically.
  - **The block comes later:** the ball is all but at the bar (about the last 10% before it crosses), clearly headed between the posts.
  - **The dive is quicker:** the new diver (1b) is only on screen for about 0.15 s before his hands meet it.
  - **After:** the ball is knocked down and away, and he drops out of view.

**Big play**

> "It should say 38 yard reception, or run, or pass, or whatever"

- **Cause:** detection knows the play type (`Rush` or `Pass Reception` in `alerts.football`) but only writes "38 YARDS".
- **Fix:**
  - **Detection:** write the kind, giving "38 YD RUN" or "38 YD RECEPTION".
  - **When the fantasy player is the quarterback:** for a fantasy alert, if the matched player is the passer, not the receiver, it becomes "38 YD PASS". This is set where `fantasy_tag` finds the name.
  - **Width:** "38 YD RECEPTION" fits on one line.

**Red zone**

> "The 'Addison' part is hard to read because of that red line in between the J and the A"

- **Cause:** the 20-yard line and the pulsing red end zone run behind the player's name.
- **Fix:** the name gets its own dark backing strip, so nothing crosses it.

## 3. Hockey

**Penalty box**

> "When the player enters, his lower body disappears before the door is closed"

- **Cause:** halfway through his step up, the code switches him to "behind the boards" and the solid boards cover his legs, even inside the open doorway.
- **Fix:** draw in this order:
  1. the dark doorway
  2. him, full body
  3. the boards on either side of the doorway (hiding him only outside it)
  4. the swinging door panel, in front
- **The result:** you see his legs through the open doorway until the door swings shut across them. His skates are trimmed at the threshold so they never show on the ice below the boards.

**Penalty shot (goal and save)**

> "Can we have the shooter actually move his stick to shoot the puck? Same with the save"

- **Cause:** the stick is a fixed pair of lines, and the puck just leaves.
- **Fix:** animate the stick through four positions:
  1. carrying the puck low, blade cupping it as he dekes
  2. a short wind-up, the blade drawn back
  3. the shot, the blade sweeping forward as the puck leaves on the release frame
  4. the follow-through, the blade high in front
- **Same in both** the goal and the save versions.

## 4. Soccer

**Penalty kick saved**

> "the goalie should land on the ground after saving instead of hovering in the air"

- **Fix:** after the touch, he keeps falling. He lands on his side on the grass at the far post, with a small dust puff and his body lying along the ground line, and the screen holds there while the ball goes away past the post.

## 5. Baseball

**Home run**

> "Make it so the bat doesn't just do a 360... Maybe he hits it and then drops the bat like how hitters do"

- **Fix:** re-key the swing:
  1. the load
  2. the hands driving forward
  3. level through the zone at contact
  4. a one-handed finish, the bat ending high over the front shoulder (no wrap-around)
  5. **the drop:** he lets go, and the bat tumbles once and lands on the dirt beside the plate with a small bounce, as he takes his first steps toward first base
- **Unchanged:** the outfield shot and the fireworks.

**Walk-off**

> "when the guy slides in safe, the catcher leaves quickly and all the other teammates run in and jump around"

- **Fix (same scene, no cut to a separate pile):**
  1. **The slide:** the slide and SAFE, as now.
  2. **The catcher:** gets up and jogs off the right edge.
  3. **The teammates:** four players in the team's colours run in from the left and jump up and down around the runner at the plate, each on its own rhythm, with a little confetti.
  4. **The card:** WALK-OFF WIN and the score.

## 6. Order of work, and what you'll see

| Batch | Alerts that change | Review |
|---|---|---|
| 1. Football kicks | all field goals, extra point, blocked kick (1a, 1b, crossbar, short, no-reason) | 8 alerts on the review page |
| 2. Football plays | Receiving TD, Pick six, Interception (1c), Rushing TD, Fumble, Big play, Red zone | 7 |
| 3. Hockey | every goal (1f glove), penalty box, penalty shot goal and save | 7 |
| 4. Soccer | yellow, red, second yellow (1e), penalty kick saved | 4 |
| 5. Baseball | home run, walk-off | 2 |
| 6. Basketball | the shared hoop (1d): win, milestone, big run | 3 |

**Each batch:** build → contact sheet checked → `check.py` → republish the review page (changed alerts back in To review) → commit.

**New art** (1b diver, 1e referee, 1f glove) gets a sprite sheet on the review page before it goes into the animations, per the art sign-off rule.

## Not reviewed yet (no tick, no notes)

- **Football:** extra point, wide left, wide right, hits upright, 2-point conversion, safety
- **Hockey:** hockey goal, empty-net goal, shorthanded goal, overtime goal, penalty shot save
- **Soccer:** soccer goal, penalty kick scored, penalty kick missed, own goal, red card, second yellow
- **Baseball:** run scored
- **Basketball:** milestone, big run
- **General:** win, close game late, fantasy lead change
- **Colours:** the Rams vs Chargers colour fix, the team colours sheet

Several of these are covered by notes that say "same for all": the cards, hockey goals, field goals and basketball. They'll come back changed for review anyway.
