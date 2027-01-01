# SolarEdge Optimizers Card

A Home Assistant dashboard card for the
[SolarEdge Optimizers](../README.md)
integration. It shows every optimizer on your site at once:

- **Day navigator.** Step back through earlier days, pick one from the
  calendar, or jump back to today.
- **Summary.** Energy produced so far today, output now, how many optimizers
  are producing, how many have a problem, and when the portal last heard from
  the site. For an earlier day: its energy, peak output and how many
  optimizers produced anything.
- **Strings.** Each string's output now and energy so far, or for an earlier
  day its energy and peak.
- **Panel map.** One tile per optimizer, grouped by string or by
  [comparison group](#grouping-the-panel-map). Today each tile
  shows its output now and its energy so far, shaded by output; for an
  earlier day it shows the day's total, shaded by energy. Optimizers with a
  health problem get a coloured ring, an icon and the problem written on the
  tile.
- **Predicted generation (optional).** A forecast for the site and for each
  string from Home Assistant's Forecast.Solar integration, with how much of
  it you've produced, and a dashed forecast line on the output curve.
- **Output curve.** The site's total optimizer output through the day.
- **Lowest output vs peers.** The optimizers producing least compared with
  the median of their string, or of their
  [comparison group](../README.md#comparison-groups), with 100% marked. For an earlier day this
  compares each optimizer's energy instead.

Hover over a tile or bar for its details, and click it to open the
optimizer's health entity.

![The card with made-up data](images/screenshot.png)

There's also an LCARS-inspired style (`style: lcars`), with an elbow frame,
sidebar readouts, pill-shaped optimizer buttons and a red-alert pulse on
faults:

![The LCARS style with forecasts, with made-up data](images/screenshot-lcars.png)

The card needs no setup. It finds the optimizers through the integration, so
renamed entities, and optimizers added later, are picked up automatically.
Optimizers you've disabled (such as replaced units the portal still lists)
are left out.

## Installation

The card comes with the integration (version 0.3 or later), which adds it to
your dashboard resources by itself. After installing or updating the
integration, restart Home Assistant and reload your browser. In the companion
apps, close and reopen the app.

If your dashboard resources are managed in YAML, Home Assistant loads the card
without listing it there, and you don't need to add anything.

### Moving from the separate card

The card used to be installed on its own, from the
`SolarEdge-Optimizers-Card` repository. To switch:

1. Update the integration to 0.3 or later and restart Home Assistant.
2. Remove the old card: in HACS, open **SolarEdge Optimizers Card** and choose
   **⋮ → Remove**. If you installed it by hand, delete its entry under
   **Settings → Dashboards → ⋮ → Resources**, then the file in `config/www/`.
3. Reload your browser.

Your dashboards stay as they are: the card's type and options haven't changed.
Until the old copy is removed, whichever one loads first is used.

## Usage

Edit a dashboard, choose **Add card** and search for **SolarEdge
Optimizers**, or add it in YAML:

```yaml
type: custom:solaredge-optimizers-card
```

For a dashboard of its own, see [`examples/dashboard.yaml`](../examples/dashboard.yaml).
It's a single-card *panel* view, so the map uses the full width.

### Options

| Option | Default | Description |
| --- | --- | --- |
| `title` | `Solar optimizers` | Card title. Set to `""` to hide it. |
| `style` | `default` | `default` follows your Home Assistant theme. `lcars` uses the LCARS-inspired black panel. |
| `lcars_font` | `true` | With `style: lcars`, load the Antonio typeface from Google Fonts. Set to `false` to make no external request; a condensed system font is used instead. |
| `show_history` | `true` | Show the output curve for the selected day. |
| `group_by` | `string` | How to group the panel map: `string` or `comparison_group`. See [Grouping the panel map](#grouping-the-panel-map). |
| `show_weakest` | `5` | How many optimizers to list under *Lowest output vs peers*. `0` hides the list. |
| `max_power` | (highest current output) | Fix the power that gets the darkest shade, e.g. your optimizers' rated power. By default the shading is relative to the best optimizer right now. |
| `site` | (all sites) | Only show the site whose device name contains this text. |
| `forecast` | `true` | Show predicted generation when Forecast.Solar is set up. `false` hides it. |
| `inverter_power` | (from the model) | The inverter's AC limit in W, which caps the combined forecast of the strings on it. Normally read from the inverter's model. A number applies to every inverter; for several, use `{"Inverter name": watts}`. See [Strings sharing an inverter](#strings-sharing-an-inverter). |
| `forecast_strings` | (none) | Which Forecast.Solar entry belongs to each string, by entry name or ID. See [step 4](#step-4-match-each-string-to-its-forecast). |
| `forecast_calibration` | `true` | Scale each forecast by how it compared with what the panels really produced on recent clear days. `false` shows Forecast.Solar's figures unchanged. See [Calibration](#calibration). |
| `forecast_match_names` | `true` | Match Forecast.Solar entries named after strings (such as *1.1* or *1.1 + 1.2*) automatically. `false` turns that off. |

All of these can also be set in the card's visual editor.

### Grouping the panel map

If you've set up [comparison groups](../README.md#comparison-groups) in the
integration, the map can show a section for each of them instead of for each
string. Choose **Comparison group** under **Group the panel map by** in the
visual editor, or in YAML:

```yaml
type: custom:solaredge-optimizers-card
group_by: comparison_group
```

Optimizers that aren't in a group stay under their string, below the groups.
Without any groups, the map is grouped by string.

Forecasts are matched to strings, so a group only shows a forecast if it's
made up of whole strings that all have one. The site's forecast is the same
either way.

## Predicted generation

The card can show how much your panels were expected to produce, next to what
they actually produced, for the whole site and for each string. The forecast
comes from Home Assistant's built-in
[Forecast.Solar](https://www.home-assistant.io/integrations/forecast_solar/)
integration.

**It needs an internet connection.** Home Assistant downloads the forecast
from forecast.solar, sending the location, tilt, direction and size you give
it. The card itself doesn't contact anything. Until a forecast is set up, the
card's *Forecast* figure says *Set up*; click it for a short explanation.

### How the pieces fit together

There are two kinds of names involved, and they come from different places:

- **String names** come from your SolarEdge site layout. The card shows them
  as the headings over each group of optimizers, such as *String 1.1*. You
  can't change these; they're whatever the SolarEdge portal calls your
  strings. *String 1.1* and *1.1* mean the same string everywhere in the card.
- **Forecast names** are names you give your Forecast.Solar entries.
  Forecast.Solar creates entries without a name, so you rename them yourself
  (step 3).

Matching a string to a forecast tells the card "the panels in string 1.1 are
on the south roof, so compare them with the south roof forecast". Strings on
the same roof face can share one forecast.

**The simplest way is to name each entry after its string**, such as *1.1*,
or *1.1 + 1.2* for two strings on the same roof face. The card then matches
them by itself and step 4 is done.

### What the card works out for you

The integration reads your layout from the portal, so the card already knows:

- **Each string's panels and their total rating.** The editor shows it under
  each string, such as *16 panels × 320 W = 5,120 W*: that's the figure to
  enter as *Total Watt peak power* in step 1.
- **Whether each entry's size is right.** If an entry's size doesn't match
  the panels of the strings using it, the editor says so and what to change.
- **How to split a shared entry.** When strings on one roof face share an
  entry, its forecast is divided between them by their panels' rating.
- **Each optimizer's share.** Hover over a panel to compare it with its share
  of the forecast.
- **The inverter's AC limit**, for capping the forecast (see
  [Strings sharing an inverter](#strings-sharing-an-inverter)).
- **How far off each forecast usually is**, learned from recent clear days
  (see [Calibration](#calibration)).

What it can't know is each roof face's tilt and direction, which is why the
Forecast.Solar entries are still needed.

### Before you start

For each roof face that has panels, note:

| | What it means | Example |
| --- | --- | --- |
| Strings | Which strings have panels on this face. In the card, hover over a panel tile to see its string. | 1.1 |
| Tilt | Angle of the panels from horizontal: 0° is flat, 90° is vertical. Most pitched roofs are 20–45°. | 30° |
| Direction | The compass direction the panels face: 0° north, 90° east, 180° south, 270° west. A compass app held flat against a panel, or your installer's design documents, will tell you. | 180° |
| Size | Total rated power of the panels on this face in watts. The card's editor shows each string's total; otherwise it's the number of panels × each panel's rating, from the panel's label or your installation paperwork. | 16 × 320 W = 5,120 W |

If one string covers two roof faces, use the face where most of its panels
are.

### Step 1: Add Forecast.Solar once per roof face

Do this once for each roof face, so three faces means three Forecast.Solar
entries. Each entry describes one face; the free plan allows one face per
entry.

1. Go to **Settings → Devices & services → Add integration** and choose
   **Forecast.Solar**
   ([shortcut](https://my.home-assistant.io/redirect/config_flow_start/?domain=forecast_solar)).
2. On the first screen keep **Enter fixed coordinates**, **Enter a fixed
   tilt** and **Enter a fixed direction**, and continue.
3. On the next screen:
   - **Location** is filled in with your home's location. Leave it, or move
     the pin onto your roof.
   - **Declination**: the tilt.
   - **Azimuth**: the direction.
   - **Total Watt peak power of your solar modules**: the size in watts.
4. Submit, then repeat for the next roof face.

Leave Forecast.Solar's own *Inverter size* option (under **Configure**)
empty. It caps each entry on its own, which doesn't help when several entries
share one inverter. The card handles that instead; see
[Strings sharing an inverter](#strings-sharing-an-inverter).

### Step 2: Check the forecasts are working

Open **Settings → Devices & services → Forecast.Solar**. Each entry has a
*Solar production forecast* device with sensors such as *Estimated energy
production - today*. During the day these should show sensible numbers within
a few minutes.

### Step 3: Name each entry

Forecast.Solar lists new entries without a name, which makes them hard to
tell apart. On the Forecast.Solar page, each entry has its roof face listed
underneath as tilt / direction / size, such as *30° / 180° / 4650W*, so you
can tell which is which. Choose **⋮** next to an entry, then **Rename**.
Name it after the string or strings on that roof face, such as *1.1* or
*1.1 + 1.2*, and the card matches it automatically. Any other name, such as
*South roof*, works too, but then you match it yourself in step 4.

If you skip this, the card's editor still lists unnamed entries by their tilt
/ direction / size, but names are clearer, and the Energy dashboard (step 5)
only shows names.

### Step 4: Match each string to its forecast

Skip this if you named the entries after their strings in step 3: the editor
shows those strings as *matched by the entry's name*.

**With the editor:** open the dashboard, choose **Edit dashboard**, then edit
this card. Under **Predicted generation** there's a list for every string;
choose the entry for the roof face that string is on, and save.

**Or in YAML:** each line is `"<string name>": <forecast name>`.

```yaml
type: custom:solaredge-optimizers-card
forecast_strings:
  "1.1": South roof
  "1.2": West roof
  "1.3": East roof
```

- The string name is the card's heading, with or without "String": `"1.1"`
  and `"String 1.1"` both work. Keep the quotes: without them YAML reads
  `1.10` as the number 1.1.
- The forecast name must match the entry's name, ignoring capitals. The editor
  saves the entry's ID instead of its name, so renaming the entry later
  doesn't break it.
- Strings you leave out simply have no forecast.
- If you don't match any strings, the card adds up every Forecast.Solar entry
  and shows only a site forecast. That's the right choice if you have a single
  entry for the whole system.

### Step 5 (optional): Show the rest of today's forecast on the chart

Steps 1–4 give you every forecast figure. This step only adds the part of
today's dashed forecast line that's still ahead. Home Assistant only shares the
full day's forecast through the Energy dashboard, so without this step the line
stops at the current time.

You can only do this if Home Assistant already has an energy sensor for your
solar production, such as *Lifetime energy* from Home Assistant's own SolarEdge
integration or your inverter's Modbus integration. The SolarEdge Optimizers
integration doesn't provide one.

1. Go to **Settings → Dashboards → Energy**.
2. Under **Solar panels**, edit your existing solar production, or choose
   **Add solar production** and pick your solar energy sensor as **Solar
   production energy**.
3. In the **Solar production forecast** section of the same dialog, tick every
   Forecast.Solar entry the card uses. They're listed by the names from
   step 3.
4. Save, then reload the dashboard with the card.

This also adds a forecast to Home Assistant's own Energy dashboard.

### Strings sharing an inverter

Each Forecast.Solar entry only knows about its own panels. If three strings
are rated 5,120 W, 5,120 W and 4,400 W, their forecasts can add up to more than
14 kW, but if all three feed one inverter rated, say, 11,400 W, the site can
never deliver more than 11,400 W. On a bright day the separate forecasts would
over-promise.

So the card adds up the forecasts of all strings on the same inverter at each
point in the day, caps the total at the inverter's AC rating, and scales each
string's forecast down in proportion. This happens automatically:

- **Which strings share an inverter** comes from the SolarEdge layout: each
  optimizer sits under its inverter.
- **The inverter's limit** comes from its *Maximum AC power* sensor, which
  the integration reads from the portal. If that's missing, it's read from the model name instead: *SE11400H* is 11,400 W, *SE10K* is
  10,000 W. To check it, open the inverter's device under
  **Settings → Devices & services → SolarEdge Optimizers**.
- If the rating can't be read, or you want a different limit, set it in the
  card's editor under **Inverter AC limit (W)**, or in YAML:

  ```yaml
  inverter_power: 11400
  ```

  With several inverters, give each one by its device name:
  `inverter_power: {"Inverter 1": 11400, "Inverter 2": 7600}`.

Click **Forecast** to see which limit is being used. The chart shows a dotted
*Inverter limit* line when the forecast or the actual output gets close to
it.

The cap needs the forecast through the day, not just its total. For earlier
days Home Assistant has recorded that, so the cap is exact. For today it's
exact if you've done step 5. Without step 5 the card can only cap the part of
today that's already been recorded, so on a day the inverter limits output,
today's forecast total can read a little high until the day is over.

If you leave every string unmatched, the card treats all Forecast.Solar
entries as one site forecast and caps it at the inverter's rating, or at the
inverters' ratings added up if there are several.

### Calibration

Forecast.Solar works from your location, the roof's tilt and direction, the
panels' size and a weather forecast. It doesn't know about trees or chimneys
shading the roof, dirty panels, wiring losses, or how efficient your panels
and inverter really are, so its forecast can be well above what your system
ever makes (or, less often, below).

The card corrects for this by itself. Once a day it looks back over the last
3 weeks and, for each Forecast.Solar entry:

1. **Finds the clear days.** A clear day is one where output held steady
   through each hour around the middle of the day, instead of dipping as
   clouds passed. Home Assistant's hourly statistics record each hour's
   lowest and highest reading, which shows this. Days the forecast itself
   expected to be dull are left out too.
2. **Compares each optimizer with its share of the forecast** on those days.
   The middle value is used, so a faulty or shaded panel doesn't skew it; the
   health sensors report those instead.
3. **Scales the forecast** by the typical ratio across the clear days. A
   forecast that's usually 40% too high is multiplied by about 0.7.

Hours when the panels were really held back by the inverter's limit are left
out, since they don't show what the panels could have made.

It needs 3 clear days before it starts. Until then the forecast is shown as
Forecast.Solar gives it. Click **Forecast** to see each string's factor, such
as *calibrated × 0.68 from 7 clear days*, or how many clear days have been
found so far. The factor is kept between 0.2 and 1.5, and the same factor
applies to earlier days, so they compare like with like.

The calibration uses the history Home Assistant has already recorded, so it
works straight away if Forecast.Solar has been running for a while. If you
change an entry's tilt, direction or size, its calibration catches up over the
following weeks.

To see Forecast.Solar's figures unchanged, untick **Calibrate the forecast
from past clear days** in the editor, or set `forecast_calibration: false`.

### What you'll see

- **Forecast**, next to the day's energy: the forecast total for the day.
  - Today, with how much you've produced so far as a percentage of what the
    forecast expected *by now*, such as *96% of expected*.
  - For an earlier day, the day's total as a percentage of that day's forecast,
    such as *Actual 92%*.
- **In each string's heading**: *forecast 21.9 kWh · 104%*, the same
  comparison for that string. A string that's well under its own forecast on a
  clear day, while the others are close to theirs, is worth a look.
- **A dashed forecast line** on the output curve. Hover over the chart to
  compare actual and forecast at any time.
- **Click Forecast** to see which forecast each string uses.

Forecasts are approximate. Calibration takes care of shading and losses that
are the same every day, but not of a cloudy day the weather forecast missed.
Compare strings against their forecast over several days rather than reading
much into a single cloudy one.

Earlier days only have a forecast from when you set Forecast.Solar up, because
the card uses what Home Assistant recorded at the time.

On the free Forecast.Solar plan, Home Assistant refreshes each entry once an
hour. Forecast.Solar limits free requests per hour, and a few entries stay well
within it.

### Troubleshooting

| What you see | Why, and what to do |
| --- | --- |
| *Forecast: Set up* | No Forecast.Solar entries were found. Do step 1, then reload the page. |
| A string has no *forecast* in its heading | It isn't matched. Check step 4: the string name is quoted and matches the heading. |
| Forecast is *–* | The entry's sensors aren't reporting yet, or Home Assistant can't reach forecast.solar. Check the entry on the Forecast.Solar page. |
| The dashed line stops at the current time | Expected without step 5. |
| Percentages look far off for one string | Check that string's entry: tilt, direction and especially size. A wrong size shifts the percentage in proportion. The editor warns when an entry's size doesn't match its strings' panels. |
| Forecast is far above what you produce, even on clear days | Check the Forecast note: calibration needs 3 clear days in the last 3 weeks before it applies. If it says *calibrating*, it hasn't found them yet. Also check the entry's size and direction (step 1). |
| *calibrating: 0 of 3 clear days* for weeks | Hours with no statistics, or a long run of cloudy weather. The optimizers' power sensors need long-term statistics, which they have by default. |
| The editor shows no panel ratings | The integration couldn't read them from the portal. Enter the size from the panels' labels or your installation paperwork (step 1). |
| Forecast flattens at the inverter limit | Expected on bright days: see [Strings sharing an inverter](#strings-sharing-an-inverter). |
| *rating couldn't be read* in the Forecast note | Set **Inverter AC limit (W)** in the card's editor. |
| "Add plane" asks for an API key | Each entry is one roof face on the free plan. Add another entry instead (step 1). |


## How it reads the data

The card uses the entities the integration creates for each optimizer:
Health, Output vs peers, Power, Module voltage and Last measurement. The map
shows the integration's confirmed health status, so a tile only turns red
after the integration's *consecutive bad samples* check agrees. Health is
only known for the present, so earlier days show energy without problem
markers.

### Energy

The integration reports power, not energy, so the card works energy out from
the power statistics Home Assistant's Recorder keeps for every power sensor.
These are five-minute averages, which it adds up over the day. That has a few
consequences:

- **It's an estimate.** The portal only updates each optimizer every few
  minutes, so energy is accurate to a few percent, not to the watt-hour. For
  billing-grade numbers use your inverter's or meter's energy sensor.
- **History starts when you installed the integration.** Earlier days show
  no data.
- **Older days are hourly.** Five-minute statistics are kept as long as the
  Recorder keeps history (10 days by default). After that the card uses the
  hourly statistics, which are kept indefinitely: the totals stay the same but
  the curve is coarser.
- **Today trails slightly.** Statistics are compiled every five minutes, so
  the card adds the current reading for the last few minutes.
- **Days follow your browser's time zone.**

The Recorder needs to be running (it is by default) and must not exclude the
optimizers' power sensors.

The map's shading uses a single blue scale. Problems use orange (low output)
and red (no output, not reporting, stuck in safe mode), and always come with
an icon and a label, so they don't rely on colour alone. The LCARS style
keeps the same meaning: blue shading for power, orange and red buttons for
problems, with the problem written on the button. Its red-alert pulse stops
if your device is set to reduce motion.
