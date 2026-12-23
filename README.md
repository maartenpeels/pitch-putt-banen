# Pitch & putt-banen

De banenlijst van de app Pitch & Putt Maatje. De app haalt hooguit één keer per dag de nieuwste lijst op:
<https://maartenpeels.github.io/pitch-putt-banen/v1/courses.json>

## Een baan toevoegen of verbeteren

1. Open [courses.json](courses.json) en kies het potlood (bewerken).
2. Kopieer een baan, pas de gegevens aan en geef hem het volgende vrije nummer.
3. Sla op met "Commit changes".

GitHub controleert het bestand. Klopt alles, dan staat het binnen enkele minuten online. Klopt er iets niet, dan verandert er online niets en krijg je een mail. Onder [Actions](../../actions) staat wat er mis is.

```json
{
  "id": 24,
  "name": "Voorbeeldbaan",
  "holes": 18,
  "kind": "pitch-putt",
  "street": "Dorpsstraat 1",
  "postalCode": "1234 AB",
  "city": "Voorbeeld",
  "phone": "0123-456789",
  "email": "info@voorbeeld.nl"
}
```

| Veld | Uitleg |
|---|---|
| `id`, `name`, `holes`, `kind` | Verplicht. `holes` is 9 of 18 |
| `kind` | `pitch-putt`, `shortgolf` of `par3` (par 3-baan van een golfclub) |
| `access` | Alleen als je niet zomaar mag spelen: `permit` (baanpermissie) of `handicap` (handicap 54) |
| `street`, `postalCode`, `city`, `phone`, `email` | Laat de regel weg als je het niet weet |
| `sortName` | Als de baan onder een andere naam gesorteerd moet worden, zoals "Lohr" voor 't Lohr |
| `closed` | `true` als de baan voorgoed dicht is. Niet voor een winterstop |
| `landscape` | Mag weg blijven. Kiest zelf lagen van het getekende landschap, zoals `{ "background": "dunes", "water": true }`. De keuzes staan in [check.py](check.py) |

## Aanvragen van anderen

Iedereen kan een baan aanvragen met [het formulier](https://github.com/maartenpeels/pitch-putt-banen/issues/new?template=nieuwe-baan.yml).

1. GitHub controleert de aanvraag, geeft de baan het volgende vrije nummer en zet de wijziging klaar op een eigen branch. In een reactie staat wat er mist, of een link naar de wijziging.
2. Kijk de gegevens na op de website van de baan. Klopt er iets niet, pas dan de aanvraag aan. De wijziging wordt daarna opnieuw gemaakt.
3. Volg de link, kies "Create pull request" en daarna "Merge". Pas dan komt de baan online.

Er komt nooit iets online zonder die laatste stap. Na elke wijziging van de lijst krijgen de aanvragen die nog open staan vanzelf een nieuw nummer.

## Regels

- **Een nummer hoort voor altijd bij dezelfde baan.** De rondes van spelers verwijzen ernaar.
- **Haal nooit een baan weg.** Zet hem op `"closed": true`. Oude rondes houden dan hun naam.
- **Geef deze repository geen andere naam** en maak hem niet privé. Het adres zit in de app.
- Een nieuw veld mag erbij in `v1`. Verandert er iets waar oude apps niet mee overweg kunnen, maak dan `v2` en laat `v1` staan.

## Zelf controleren

```bash
python3 -m unittest
python3 check.py
```
