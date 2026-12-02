# Änderungen / Changelog

## 1.0.4

- Serverzertifikate werden bei POP3 und STARTTLS geprüft (vorher verschlüsselt, aber ungeprüft).
- Schutz vor Mailschleifen: keine Antwort auf Unzustellbarkeitsmeldungen, Abwesenheitsnotizen, Mailinglisten und die eigene Adresse; Antworten tragen `Auto-Submitted: auto-replied`.
- Alle wartenden Nachrichten werden abgearbeitet (bis 20 pro Lauf, älteste zuerst); unbrauchbare Nachrichten werden gelöscht statt die Warteschlange zu blockieren.
- Antworten enthalten `In-Reply-To` und `References`.
- Betreff wird vor dem UMSKT-Aufruf geprüft; bei ungültigem Format wird ein Hilfetext gesendet.
- Neue optionale Datei `/etc/umsktmail/allowed_senders.txt`.
- Dienst läuft als Systembenutzer `umsktmail` statt root, mit zusätzlicher systemd-Absicherung.
- Build setzt Dateirechte selbst (Upload über die GitHub-Weboberfläche verliert Ausführungsrechte).

## 1.0.3

- Erste veröffentlichte Fassung.
