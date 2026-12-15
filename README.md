# ildevice-translations

Display names for ildevice properties, in English and Korean: what a property, its states and its
event types are called on screen. Consumers such as
[ildevice-homeassistant](https://github.com/3735943886/ildevice-homeassistant) and
[ildevice-homey](https://github.com/3735943886/ildevice-homey) take this catalog and turn it into
their platform's own form, such as Home Assistant translation files or Homey capability titles. The
catalog itself knows nothing about any platform.

Fix a name or add a language here, not in a consumer.

## Format

`translations/<language>.json`, one file per language. `en.json` is the reference: other languages
translate its entries and add none of their own.

```json
{
  "properties": {
    "pm25": { "name": "Pm2.5" },
    "cycle_phase": {
      "name": "Cycle phase",
      "states": { "rinsing": "Rinsing", "washing": "Washing" }
    },
    "notification": {
      "name": "Notification",
      "events": { "course_complete": "Course complete" }
    }
  },
  "roles": {
    "fan_speed": { "states": { "low": "Low", "high": "High" } }
  }
}
```

- **`properties.<key>`**: one property.
  - `name`: what the property is called.
  - `states`: the texts of a select's options or of an enumerated value, keyed by the value as the
    device sends it.
  - `events`: the texts of an event property's kinds.
  - Each of the three parts is optional.
- **The key**: the property's default name made into a slug. The default name is its `label` when
  the descriptor gives one, else the property name made readable (`_` as spaces). To make the slug,
  lower-case it and turn every run of characters other than `a-z` and `0-9` into one `_`, trimmed at
  both ends. So `Cycle energy` and `cycle_energy` both give `cycle_energy`. Drivers label one property
  differently, so the label rather than the property decides.
- **`roles.<role>.states`**: the texts of the values of whichever property plays an
  [ildevice](https://github.com/3735943886/ildevice) role in a composite. Examples are a climate
  device's `fan_speed` and a humidifier's `mode`. A consumer that shows the composite as one control
  takes the values' texts from here.

A consumer looks a text up by key and falls back to its own default when the catalog has none. A
key the consumer never meets costs nothing, so an entry stays even when only some devices use it.

## Using it

Pin a commit or tag, copy or vendor `translations/*.json`, and convert them at build time. Keep the
copy unedited, so the next sync replaces it whole. Home Assistant, for example, reads translations
only from an integration's own folder, so ildevice-homeassistant writes this catalog into the
`entity` section of its `translations/<lang>.json` and checks in a test that they still match.

## Contributing

Edit `translations/en.json` and the other languages together, then run:

```
python tools/check.py
```

It fails when a file is not a JSON object with no key twice, when a key is not a slug, when a state or
event value is not a valid Home Assistant translation key (lowercase letters, digits, `_` and `-`), when
a language has an entry, state or event `en.json` lacks or other `{placeholders}`, or when a file is not
in the canonical layout. `python tools/check.py --fix` rewrites the files into that layout: 2-space
indent, UTF-8 text unescaped, properties and roles sorted, fields in the order name, states, events.
States and events keep the order you write them in.

It also warns, without failing, about stray spaces, translations identical to the English text, and
entries a language has not translated yet; in CI these appear in the job summary. CI runs the check on
every pull request, and master only takes pull requests that pass it.

## Origin and license

The catalog started as the entity translations of
[rusthinq-local](https://github.com/3735943886/rusthinq-local), moved here unchanged, without that
integration's own `status_*` entities. Much of it, the Korean texts in particular, was written there
by its contributors Jung, Jin Hyuk (salbang) and Lee (saya6k).

GPL-2.0-or-later, like rusthinq-local ([COPYING](COPYING)).
