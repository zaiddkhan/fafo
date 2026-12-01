import 'package:flutter/widgets.dart';

/// Where the share sheet anchors on iPad (it's a popover there and throws
/// without one). Ignored on iPhone and Android.
Rect? shareOrigin(BuildContext context) {
  final box = context.findRenderObject();
  if (box is! RenderBox || !box.hasSize) return null;
  return box.localToGlobal(Offset.zero) & box.size;
}
