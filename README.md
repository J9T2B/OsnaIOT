# Smart City Osnabrück

Eine Home Assistant Integration für die [Datenplattform Osnabrück](https://datenplattform.osnabrueck.de/) – 749 öffentliche IoT-Stationen der Stadt, direkt in dein Smart Home.

---

## Features

* **9 Datenkategorien** – Parken, E-Ladestationen, Verkehrszählung, Grundwasser, Wetter, Bodensensoren, Pegelmessung u. a.
* **GPS-Pin auf der Karte** – jede Station erscheint als Device Tracker mit ihren echten Koordinaten
* **Mehrere Stationen gleichzeitig** – Kategorie wählen oder per Freitext suchen, beliebig viele Stationen per UI auswählen
* **Jederzeit anpassbar** – Stationen nachträglich hinzufügen/entfernen über „Konfigurieren"
* **Standard HA Device Classes & Icons** – funktioniert sofort mit Automationen, History und Statistiken

---

## Installation

### Via HACS (empfohlen)

1. HACS öffnen → **Integrationen** → Menü oben rechts → **Custom repositories**
2. URL dieses Repositories eintragen, Kategorie: **Integration**
3. „Smart City Osnabrück" suchen und installieren
4. Home Assistant neu starten

### Manuell

1. Dieses Repository als ZIP herunterladen
2. Ordner `custom_components/osnabrueck_smartcity` in dein HA-Verzeichnis `config/custom_components/` kopieren
3. Home Assistant neu starten

---

## Einrichtung

1. **Einstellungen → Geräte & Dienste → Integration hinzufügen → Smart City Osnabrück**
2. Kategorie wählen (z. B. `Parken`, `E-Ladestationen`) oder per Freitext suchen (z. B. `Nettebad`)
3. Passende Station(en) aus der Liste auswählen
4. Für weitere Kategorien die Integration einfach erneut hinzufügen

Stationen lassen sich jederzeit unter **Einstellungen → Geräte & Dienste → Smart City Osnabrück → Konfigurieren** anpassen – dort auch das Abfrageintervall (Standard: 5 min).

---

## Datenkategorien

| Kategorie | Stationen | Beispieldaten |
| --- | --- | --- |
| Parken (Parkhäuser & Parkplätze) | 45 | Freie Plätze Vitihof-Garage, Belegtstatus einzelner Stellplätze |
| Behindertenparkplätze | 84 | Belegtstatus (Frei/Belegt) |
| E-Ladestationen | 105 | Status der Ladepunkte |
| Verkehrszählung | 66+ | PKW, LKW, Busse, Radverkehr je Zählstelle |
| Grundwasser (GWM) | 300+ | Pegel, Wassertemperatur, Luftdruck |
| Wetterstationen | 10+ | Temperatur, Luftfeuchte, Blitze |
| Bodensensoren | 5+ | Bodenfeuchte in 30/60/90 cm (Baumbewässerung) |
| Pegelmessung | 8+ | Gewässerpegel Thiener Mühlenbach |
| Suche nach Name | alle 749 | Freitextsuche |

## Entitäten

Pro ausgewählter Station entstehen:

| Entität | Typ | Details |
| --- | --- | --- |
| Ein Sensor je Messwert (Datastream) | `sensor` | Einheit & Device Class automatisch, Zahlenwerte mit Statistik |
| Standort | `device_tracker` | GPS-Pin auf der Karte (Lovelace Map Card) |

Alle Sensoren haben `measured_at` als Zusatzattribut (Zeitstempel der letzten Messung).

---

## Beispiel-Automation

```yaml
automation:
  - alias: "Vitihof fast voll"
    trigger:
      - platform: numeric_state
        entity_id: sensor.parkhaus_vitihof_garage_anzahl_freier_parpklatze_im_parkhaus_vitihof_garage
        below: 10
    action:
      - service: notify.mobile_app
        data:
          message: "Vitihof-Garage: nur noch {{ trigger.to_state.state }} freie Plätze!"
```

---

## Voraussetzungen

* Home Assistant ≥ 2024.11
* Internetverbindung (API: `daten-api.osnabrueck.de`)
* Keine Zugangsdaten erforderlich – die API ist öffentlich

## Technischer Hintergrund

Die Integration nutzt die offizielle Daten-API der Stadt: einen [FROST-Server](https://www.iosb.fraunhofer.de/de/projekte-produkte/frostserver.html) nach dem [OGC SensorThings](https://fraunhoferiosb.github.io/FROST-Server/sensorthingsapi/1_Home.html)-Standard. Anders als bei inoffiziellen Dashboard-APIs ist dies eine dokumentierte, öffentliche Schnittstelle.

## Lizenz

Daten © Stadt Osnabrück / [Smart City Osnabrück](https://www.smart-city-os.de/), bereitgestellt über die Datenplattform Osnabrück.
