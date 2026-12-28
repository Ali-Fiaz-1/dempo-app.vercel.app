import 'dart:math';

import 'package:material_ui/material_ui.dart';

import '../../core/theme.dart';
import 'games_screen.dart';

/// 2048: slide the tiles, join equal numbers. Score = the sum of the joined tiles.
class Game2048 extends StatefulWidget {
  const Game2048({super.key, required this.onFinished, this.best = 0});

  final void Function(int score) onFinished;
  final int best;

  @override
  State<Game2048> createState() => _Game2048State();
}

class _Game2048State extends State<Game2048> {
  final _rng = Random();
  final _focus = FocusNode();
  List<List<int>> _g = List.generate(4, (_) => List.filled(4, 0));
  int _score = 0;
  bool _over = false;
  bool _started = false;
  bool _reported = false;

  @override
  void initState() {
    super.initState();
    _restart();
  }

  @override
  void dispose() {
    _focus.dispose();
    super.dispose();
  }

  void _restart() {
    _g = List.generate(4, (_) => List.filled(4, 0));
    _score = 0;
    _over = false;
    _reported = false;
    _spawn();
    _spawn();
    _focus.requestFocus();
    setState(() => _started = true);
  }

  void _spawn() {
    final empty = [for (var y = 0; y < 4; y++) for (var x = 0; x < 4; x++) if (_g[y][x] == 0) (x, y)];
    if (empty.isEmpty) return;
    final (x, y) = empty[_rng.nextInt(empty.length)];
    _g[y][x] = _rng.nextInt(10) == 0 ? 4 : 2;
  }

  /// Slides one line to the front and joins equal neighbours. Returns the new line and the points gained.
  (List<int>, int) _slide(List<int> line) {
    final tiles = line.where((v) => v != 0).toList();
    final out = <int>[];
    var gain = 0;
    for (var i = 0; i < tiles.length; i++) {
      if (i + 1 < tiles.length && tiles[i] == tiles[i + 1]) {
        out.add(tiles[i] * 2);
        gain += tiles[i] * 2;
        i++;
      } else {
        out.add(tiles[i]);
      }
    }
    while (out.length < 4) {
      out.add(0);
    }
    return (out, gain);
  }

  void _move(int dx, int dy) {
    if (_over) return;
    var moved = false;
    var gain = 0;
    final next = List.generate(4, (y) => List<int>.from(_g[y]));
    for (var i = 0; i < 4; i++) {
      final line = [for (var j = 0; j < 4; j++) dx != 0 ? _g[i][dx > 0 ? 3 - j : j] : _g[dy > 0 ? 3 - j : j][i]];
      final (res, g) = _slide(line);
      gain += g;
      for (var j = 0; j < 4; j++) {
        if (dx != 0) {
          next[i][dx > 0 ? 3 - j : j] = res[j];
        } else {
          next[dy > 0 ? 3 - j : j][i] = res[j];
        }
      }
    }
    for (var y = 0; y < 4; y++) {
      for (var x = 0; x < 4; x++) {
        if (next[y][x] != _g[y][x]) moved = true;
      }
    }
    if (!moved) return;
    setState(() {
      _g = next;
      _score += gain;
      _spawn();
      if (!_canMove()) _over = true;
    });
    if (_over && !_reported) {
      _reported = true;
      widget.onFinished(_score);
    }
  }

  bool _canMove() {
    for (var y = 0; y < 4; y++) {
      for (var x = 0; x < 4; x++) {
        if (_g[y][x] == 0) return true;
        if (x < 3 && _g[y][x] == _g[y][x + 1]) return true;
        if (y < 3 && _g[y][x] == _g[y + 1][x]) return true;
      }
    }
    return false;
  }

  Color _tile(int v) {
    if (v == 0) return context.colors.background;
    const steps = [Color(0xFF3B5B9D), Color(0xFF2F6BFF), Color(0xFF1E9BE8), Color(0xFF14B8A6), Color(0xFF14B88A), Color(0xFF84CC16), Color(0xFFF59F0A), Color(0xFFF97316), Color(0xFFEF4565), Color(0xFFD957C8), Color(0xFF8B5CF6)];
    return steps[(log(v) / log(2)).round().clamp(1, 11) - 1];
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Focus(
      focusNode: _focus,
      onKeyEvent: (_, e) {
        final a = arrowOf(e);
        if (a == null) return KeyEventResult.ignored;
        _move(a.$1, a.$2);
        return KeyEventResult.handled;
      },
      child: Column(children: [
        Wrap(alignment: WrapAlignment.center, crossAxisAlignment: WrapCrossAlignment.center, spacing: 10, runSpacing: 8, children: [
          StatPill('Score', '$_score'),
          StatPill('Best', '${max(widget.best, _score)}'),
          OutlinedButton.icon(onPressed: _restart, icon: const Icon(Icons.refresh, size: 18), label: Text(_started ? 'New game' : 'Start')),
        ]),
        const SizedBox(height: 8),
        ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 380),
          child: AspectRatio(
            aspectRatio: 1,
            child: GestureDetector(
              onTap: () => _focus.requestFocus(),
              onPanEnd: (d) {
                final v = d.velocity.pixelsPerSecond;
                if (v.distance < 100) return;
                if (v.dx.abs() > v.dy.abs()) {
                  _move(v.dx > 0 ? 1 : -1, 0);
                } else {
                  _move(0, v.dy > 0 ? 1 : -1);
                }
              },
              child: Container(
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(color: c.surface, borderRadius: BorderRadius.circular(12), border: Border.all(color: c.border)),
                child: Stack(children: [
                  Column(children: [
                    for (var y = 0; y < 4; y++)
                      Expanded(
                        child: Row(children: [
                          for (var x = 0; x < 4; x++)
                            Expanded(
                              child: Container(
                                margin: const EdgeInsets.all(4),
                                alignment: Alignment.center,
                                decoration: BoxDecoration(color: _tile(_g[y][x]), borderRadius: BorderRadius.circular(8)),
                                child: _g[y][x] == 0 ? null : FittedBox(child: Padding(padding: const EdgeInsets.all(6), child: Text('${_g[y][x]}', style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 28, color: Colors.white)))),
                              ),
                            ),
                        ]),
                      ),
                  ]),
                  if (_over)
                    Container(
                      color: c.background.withValues(alpha: 0.8),
                      alignment: Alignment.center,
                      child: Text('Game over: $_score', style: context.text.titleLarge?.copyWith(fontWeight: FontWeight.w800)),
                    ),
                ]),
              ),
            ),
          ),
        ),
        const SizedBox(height: 12),
        DPad(onMove: _move),
      ]),
    );
  }
}
