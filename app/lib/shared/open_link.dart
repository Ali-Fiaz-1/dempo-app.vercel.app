import 'package:web/web.dart' as web;

/// Opens a link (a meeting room, for example) in a new browser tab.
void openLink(String url) {
  web.window.open(url, '_blank');
}
