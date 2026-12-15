/// Plain geometry for the zone editor. Points are (x, y) fractions of the camera frame, 0 to 1.
library;

typedef Pt = (double, double);

double _clamp(double v) => v < 0 ? 0 : (v > 1 ? 1 : v);

Pt clampPoint(Pt p) => (_clamp(p.$1), _clamp(p.$2));

/// Is [p] inside the polygon? (Ray casting, the same rule the AI service uses for seat zones.)
bool insidePolygon(Pt p, List<Pt> poly) {
  var inside = false;
  for (var i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    final (xi, yi) = poly[i];
    final (xj, yj) = poly[j];
    if ((yi > p.$2) != (yj > p.$2) && p.$1 < (xj - xi) * (p.$2 - yi) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

/// Index of the corner nearest to [p] if it is within [radius] (in the same units), else null.
/// [scaleX] and [scaleY] turn fractions into pixels, so the radius works the same in both directions.
int? nearestCorner(Pt p, List<Pt> poly, {required double radius, double scaleX = 1, double scaleY = 1}) {
  int? best;
  var bestD = radius * radius;
  for (final (i, q) in poly.indexed) {
    final dx = (q.$1 - p.$1) * scaleX;
    final dy = (q.$2 - p.$2) * scaleY;
    final d = dx * dx + dy * dy;
    if (d <= bestD) {
      bestD = d;
      best = i;
    }
  }
  return best;
}

/// The polygon as the API wants it: [[x, y], ...], rounded to 4 decimals.
List<List<double>> toApi(List<Pt> poly) => [
      for (final (x, y) in poly) [double.parse(_clamp(x).toStringAsFixed(4)), double.parse(_clamp(y).toStringAsFixed(4))],
    ];
