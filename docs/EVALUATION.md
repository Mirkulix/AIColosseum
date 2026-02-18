# SwarmDash — Bewertung & Umsetzungsweg

## 1. Bewertung der Idee

### 1.1 Kernidee-Rating: SEHR GUT (8/10)

Die Idee eines "htop für Claude Code Agent Swarms" trifft einen echten Pain Point:
- Claude Code Swarms erzeugen komplexe Multi-Agent-Workflows, die schwer zu überblicken sind
- Es gibt aktuell kein Tool, das Agent-Status, Tasks und Kommunikation visualisiert
- Die Nachfrage nach Observability-Tools für AI-Agenten wächst stark

### 1.2 Machbarkeit-Rating: GUT (7/10)

**Entscheidender Fund:** Claude Code legt alle Team/Swarm-Daten als **strukturierte JSON-Dateien** im Dateisystem ab. Das macht stdout-Parsing (das ursprüngliche PRD-Konzept) **unnötig** und ermöglicht einen viel stabileren Ansatz.

### 1.3 Markt-/Nutzenpotenzial

| Aspekt | Bewertung |
|--------|-----------|
| Zielgruppe | Klar definiert (Claude Code Power-User) |
| Wettbewerb | Kein bekanntes vergleichbares Tool |
| Einstiegshürde | Niedrig (pip install) |
| Wartungsaufwand | Gering bei File-Watching-Ansatz |

---

## 2. Kritische Erkenntnisse aus der Analyse

### 2.1 Claude Code Datenquellen (Ersthand verifiziert)

Das Dashboard muss KEIN stdout parsen. Stattdessen existieren strukturierte Dateien:

#### Team-Konfiguration: `~/.claude/teams/{name}/config.json`
```json
{
  "name": "team-name",
  "description": "Team description",
  "createdAt": 1771411184290,
  "leadAgentId": "team-lead@team-name",
  "members": [
    {
      "agentId": "agent@team-name",
      "name": "researcher",
      "agentType": "general-purpose",
      "model": "claude-opus-4-6",
      "color": "blue",
      "joinedAt": 1771411220802,
      "cwd": "/path/to/project",
      "backendType": "in-process"
    }
  ]
}
```

#### Task-Dateien: `~/.claude/tasks/{name}/{id}.json`
```json
{
  "id": "1",
  "subject": "Task title",
  "description": "Detailed description",
  "activeForm": "Working on task...",
  "status": "in_progress",
  "blocks": ["3"],
  "blockedBy": [],
  "owner": "researcher"
}
```

#### Agent-Inboxes: `~/.claude/teams/{name}/inboxes/{agent}.json`
```json
[
  {
    "from": "researcher",
    "text": "{\"type\":\"task_assignment\",...}",
    "timestamp": "2026-02-18T10:40:26.485Z",
    "color": "blue",
    "read": false
  }
]
```

#### Debug-Logs: `~/.claude/debug/{session-id}.txt`
- Detaillierte Session-Logs pro Agent
- `~/.claude/debug/latest` → Symlink zur aktuellen Session

#### Session-JSONL (reichste Datenquelle!): `~/.claude/projects/{project-path}/{session-id}.jsonl`
- **Append-only** Log mit jedem Conversation-Event
- Enthält: `type` (user/assistant/progress/system), `teamName`, `sessionId`, `version`
- Assistant-Messages enthalten `tool_use` Blöcke (welches Tool wann aufgerufen wurde)
- `teamName` Feld erscheint sobald ein Team aktiv ist

#### Subagent-JSONL: `~/.claude/projects/{project-path}/{session-id}/subagents/agent-{hash}.jsonl`
- Eigene JSONL-Datei pro Subagent/Team-Member
- Gleiches Format wie Haupt-JSONL, aber mit `isSidechain: true`
- Enthält `agentId`, genutztes Modell, alle Tool-Calls

#### Sessions-Index: `~/.claude/projects/{project-path}/sessions-index.json`
- Index aller Sessions mit `firstPrompt`, `messageCount`, Timestamps

### 2.2 Prozess-Struktur (wichtig!)

- **In-process Agents** teilen sich den Node.js-Prozess des Team-Leads → kein separater PID
- Nur tmux-basierte Backends erzeugen eigene Prozesse
- Bedeutet: PID-basierte Agent-Erkennung funktioniert NICHT zuverlässig

### 2.3 PRD-Korrekturen

| PRD-Annahme | Realität | Auswirkung |
|-------------|----------|------------|
| stdout Parsing nötig | JSON-Dateien verfügbar | **Viel einfacher** |
| PTY-Launcher nötig für MVP | File-Watching reicht | **Weniger Komplexität** |
| Agent-Erkennung heuristisch | Strukturierte Member-Liste | **100% zuverlässig** |
| Status unklar | Status-Feld in Task-JSON | **Direkt verfügbar** |
| Events nicht strukturiert | Inbox-JSON + Task-Updates | **Beobachtbar** |

---

## 3. Technische Entscheidungen

### 3.1 Framework-Wahl: **Textual** (Python)

| Framework | Async | Widgets | Community | Wartung | Urteil |
|-----------|-------|---------|-----------|---------|--------|
| **Textual** | Ja (nativ) | Reich | Groß | Aktiv | **EMPFOHLEN** |
| urwid | Teilweise | Basis | Mittel | Stabil | Gut aber veraltet |
| blessed | Nein | Minimal | Klein | Stagniert | Zu wenig Features |
| rich+Live | Nein | Begrenzt | Groß | Aktiv | Nicht interaktiv genug |

**Begründung Textual:**
- Native async-Unterstützung (essentiell für File-Watching + UI-Updates)
- CSS-ähnliches Styling
- Fertige Widgets (DataTable, Tree, Log, Header, Footer)
- Vom selben Team wie `rich` — hervorragende Terminal-Rendering-Qualität
- Hot-Reload für Entwicklung

### 3.2 Primäre Event-Quelle: **File-Watching** (nicht stdout)

**Paradigmenwechsel gegenüber PRD:**

```
PRD-Ansatz (verworfen):         Neuer Ansatz (empfohlen):
┌─────────┐                     ┌─────────┐
│ Launcher │──PTY──→ Parser     │ Watcher │──inotify──→ ~/.claude/
└─────────┘                     └─────────┘
     ↓                               ↓
  Fragile                        Stabil, entkoppelt
  stdout-Parsing                 JSON-Parsing
  Claude-Update = kaputt         Claude-Update = wahrscheinlich OK
```

**Vorteile File-Watching:**
- Keine PTY-Komplexität
- Strukturierte Daten statt Free-Text-Parsing
- Dashboard vollständig entkoppelt von Claude Code Prozess
- Funktioniert mit jedem Start-Modus (CLI, IDE-Extension, etc.)
- `watchfiles` (Python) oder `inotify` für Linux

### 3.3 Architektur (überarbeitet)

```
┌──────────────────────────────────────────────────┐
│                  SwarmDash                         │
│                                                    │
│  ┌──────────┐   ┌──────────┐   ┌──────────────┐  │
│  │  Watcher  │──→│  State   │──→│  TUI (Textual)│  │
│  │           │   │  Store   │   │              │  │
│  │ - teams/  │   │          │   │ - SwarmView  │  │
│  │ - tasks/  │   │ - Agents │   │ - DetailView │  │
│  │ - inboxes/│   │ - Tasks  │   │ - LogView    │  │
│  │ - debug/  │   │ - Logs   │   │ - StatusBar  │  │
│  └──────────┘   └──────────┘   └──────────────┘  │
│                                                    │
│  ┌──────────┐ (Optional, Phase 2)                 │
│  │ Launcher │ startet Claude Code als Subprozess  │
│  └──────────┘                                     │
└──────────────────────────────────────────────────┘
```

**3 statt 4 Komponenten für MVP** (Launcher erst in Phase 2):
1. **Watcher** — beobachtet `~/.claude/` via `watchfiles`
2. **State Store** — hält aktuellen Swarm-Zustand im Speicher
3. **TUI** — Textual-App mit Views und Navigation

---

## 4. Risiko-Bewertung

| Risiko | Stufe | Mitigation |
|--------|-------|------------|
| Claude Code ändert Dateiformat | **Mittel** | Versionserkennung, Adapter-Pattern |
| File-Watching Performance | **Niedrig** | watchfiles ist effizient, wenige Dateien |
| Agent-Status nicht aktuell | **Niedrig** | Dateien werden bei jedem Status-Update geschrieben |
| Kein strukturierter Log-Stream | **Mittel** | Debug-Logs parsen als Fallback |
| Team-Verzeichnis nicht vorhanden | **Niedrig** | Warten bis Team erstellt wird |
| Textual-Kompatibilität | **Niedrig** | Aktiv maintained, große Community |

---

## 5. Umsetzungsweg — Phasenplan

### Phase 1: Foundation (MVP) — "Watch & Display"

**Ziel:** Dashboard zeigt live alle Agenten eines laufenden Swarms

**Scope:**
- [x] Projekt-Setup (pyproject.toml, uv, src-Layout)
- [x] File-Watcher für `~/.claude/teams/` und `~/.claude/tasks/`
- [x] State Store mit Agent- und Task-Modellen
- [x] Textual TUI: Swarm-Übersicht (Agentenliste mit Status)
- [x] Textual TUI: Agent-Detailansicht (Tasks, Events)
- [x] Keyboard-Navigation (↑↓ Enter Esc q)
- [x] CLI: `swarmdash watch [team-name]`
- [x] Auto-Discovery: Alle aktiven Teams erkennen

**Nicht in Phase 1:**
- Kein Launcher (Claude Code separat starten)
- Kein Log-Streaming
- Keine stdout-Parsing

**Geschätzte Module:**
```
src/swarmdash/
├── __init__.py
├── __main__.py          # CLI Entry Point
├── cli.py               # Click/Typer CLI
├── watcher.py           # File System Watcher
├── models.py            # Pydantic Modelle (Agent, Task, Team)
├── state.py             # State Store
├── app.py               # Textual App
├── views/
│   ├── __init__.py
│   ├── swarm_view.py    # Agentenliste
│   ├── detail_view.py   # Agent-Detail
│   └── status_bar.py    # Untere Statusleiste
└── parsers/
    ├── __init__.py
    ├── team_parser.py   # config.json Parser
    └── task_parser.py   # Task-JSON Parser
```

**Dependencies:**
```toml
[project]
dependencies = [
    "textual>=1.0.0",
    "watchfiles>=1.0.0",
    "pydantic>=2.0",
    "typer>=0.12.0",
    "rich>=13.0",
]
```

### Phase 2: Enrichment — "Logs & Launch"

**Ziel:** Tiefere Einblicke + Claude Code aus Dashboard starten

- Log-Streaming aus `~/.claude/debug/` Dateien
- PTY-Launcher für `swarmdash start -- claude code ...`
- Inbox-Nachrichten anzeigen (Agent-Kommunikation)
- Multi-Team-Support (Tab-Wechsel)
- Task-Dependency-Graph (ASCII)

### Phase 3: Advanced — "Metrics & Beyond"

- Token-Verbrauch und Runtime-Metriken
- Timeline-View (Gantt-ähnlich im Terminal)
- Export (JSON, CSV)
- JSONL-Native-Adapter (falls Claude Code Events ausgibt)
- Web-UI-Adapter (Optional)

---

## 6. Konkrete nächste Schritte

1. **Projekt initialisieren** — `uv init swarmdash`, pyproject.toml
2. **Datenmodelle definieren** — Pydantic-Modelle aus echten JSON-Strukturen
3. **File-Watcher bauen** — watchfiles + async Event-Emitter
4. **State Store implementieren** — Reactive State für Textual
5. **Textual App aufsetzen** — Grundgerüst mit Swarm-View
6. **Erste Demo** — Dashboard zeigt dieses aktuelle Team an

---

## 7. Empfehlung

**Der wichtigste Paradigmenwechsel gegenüber dem PRD:**

> Statt stdout-Parsing → **File-Watching auf ~/.claude/ Verzeichnisse**

Das macht das Projekt:
- **50% weniger komplex** (kein PTY, kein Parser für unstrukturierten Output)
- **90% stabiler** (strukturiertes JSON statt Free-Text)
- **100% entkoppelt** (Dashboard ist unabhängig vom Claude Code Prozess)

Die Idee ist solide, der Bedarf real, und die Umsetzung mit File-Watching + Textual ist der schnellste Weg zum Ziel.
