# PRD: SwarmDash

**Terminal Dashboard für Claude Code Agent Swarms**

## 1. Überblick

**SwarmDash** ist ein terminalbasiertes Dashboard (TUI), das einen lokal laufenden **Claude Code Agent Swarm** visuell darstellt. Es zeigt live, welche Agenten aktiv sind, woran sie arbeiten und welche Ereignisse auftreten.

SwarmDash beobachtet die strukturierten Dateien, die Claude Code im `~/.claude/` Verzeichnis anlegt, und visualisiert diese in Echtzeit.

Ziel: "htop für AI-Agenten"

## 2. Ziele

### Primär
- Live-Status aller Agenten im Swarm anzeigen
- Navigation zwischen Agenten und Details
- Logs/Events pro Agent einsehbar
- Zero-API-Keys: Keine Schlüssel erforderlich
- CLI-nativer Workflow

### Sekundär
- Adapter-Architektur für verschiedene Eventquellen
- Erweiterbarkeit zu Desktop/Web UI

## 3. Nicht-Ziele (MVP)
- Keine direkte Steuerung von Agenten
- Keine Cloud-Synchronisation
- Keine grafische UI (Qt/Web)
- Kein stdout-Parsing (File-Watching stattdessen)

## 4. Datenquellen

SwarmDash nutzt die strukturierten JSON-Dateien von Claude Code:

| Quelle | Pfad | Inhalt |
|--------|------|--------|
| Team-Config | `~/.claude/teams/{name}/config.json` | Members, Rollen, Status |
| Tasks | `~/.claude/tasks/{name}/{id}.json` | Aufgaben, Status, Dependencies |
| Inboxes | `~/.claude/teams/{name}/inboxes/{agent}.json` | Nachrichten |
| Debug-Logs | `~/.claude/debug/{session-id}.txt` | Detaillierte Logs |

## 5. CLI-Interface

```
swarmdash watch [TEAM_NAME]     # Dashboard für ein Team (oder Auto-Discovery)
swarmdash list                  # Alle aktiven Teams auflisten
swarmdash start -- <claude args> # (Phase 2) Claude Code starten + beobachten
swarmdash --version
swarmdash --help
```

## 6. UI-Views

### Swarm View
```
 SwarmDash — team: swarmdash-eval                    3 agents | 2 running
────────────────────────────────────────────────────────────────────────────
 Agent          Type              Status      Task
────────────────────────────────────────────────────────────────────────────
▶ team-lead     team-lead         running     Design implementation roadmap
  researcher    general-purpose   completed   Research Claude Code internals
  evaluator     general-purpose   completed   Evaluate PRD and tech risks
────────────────────────────────────────────────────────────────────────────
 ↑↓ select | Enter detail | Tab switch | q quit
```

### Agent Detail View
```
 Agent: researcher                                   general-purpose
────────────────────────────────────────────────────────────────────────────
 Status: completed | Model: claude-opus-4-6 | Color: blue
 Joined: 10:40:20 | CWD: /home/mirkulix/AIColosseum

 Tasks
────────────────────────────────────────────────────────────────────────────
 #1 [completed] Research Claude Code Swarm/Team internals

 Messages
────────────────────────────────────────────────────────────────────────────
 10:40:26 → task_assignment: Research Claude Code Swarm/Team internals
────────────────────────────────────────────────────────────────────────────
 Esc back | Tab switch | q quit
```

## 7. Erfolgskriterien

- Dashboard zeigt alle Agenten eines laufenden Swarms
- Status-Updates erscheinen in <2 Sekunden
- Navigation ist flüssig
- Keine API-Keys benötigt
- Funktioniert mit standard Claude Code Installation
