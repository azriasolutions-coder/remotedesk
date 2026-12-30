import 'dart:math';

import 'package:flutter/widgets.dart';

/// What has to be sent so that the text on the other computer follows the text
/// field of the phone keyboard: first the backspaces, then the text.
class SoftKeyboardEdit {
  const SoftKeyboardEdit(this.backspaces, this.text, {this.restart = false});

  final int backspaces;
  final String text;

  /// The field has to be filled again before the next letter.
  final bool restart;
}

/// Compares the text field before and after a change by the phone keyboard.
///
/// A keyboard may replace letters that were typed before: a chosen suggestion,
/// a corrected word, a swiped word. So everything after the first difference is
/// deleted and sent again. The caret of the other computer is at the end of
/// what was typed.
///
/// [filler] is how many "1" the field starts with. Nobody typed them, they are
/// there so that backspace always has something to delete. They are never sent,
/// and deleting any number of them counts as one backspace.
SoftKeyboardEdit softKeyboardEdit(
  String oldValue,
  String newValue, {
  required int filler,
}) {
  // Compared by whole characters: two emoji can share half of their code.
  final before = oldValue.runes.toList();
  final after = newValue.runes.toList();
  final shorter = min(before.length, after.length);
  var same = 0;
  while (same < shorter && before[same] == after[same]) {
    ++same;
  }
  var untyped = 0;
  while (untyped < min(filler, before.length) && before[untyped] == 0x31) {
    ++untyped;
  }

  if (same < untyped && after.length > same) {
    // The caret was moved into the filler. Only what was added there counts,
    // and if nothing was added it was a backspace.
    var end = 0;
    while (end < shorter - same &&
        before[before.length - 1 - end] == after[after.length - 1 - end]) {
      ++end;
    }
    final added = String.fromCharCodes(after.sublist(same, after.length - end));
    return SoftKeyboardEdit(added.isEmpty ? 1 : 0, added, restart: true);
  }

  final removed = String.fromCharCodes(before.sublist(max(same, untyped)));
  final untypedRemoved = same < untyped && removed.isEmpty ? 1 : 0;
  return SoftKeyboardEdit(
    untypedRemoved + _backspacesFor(removed),
    String.fromCharCodes(after.sublist(same)),
  );
}

/// A backspace takes one letter or one vowel point, and an emoji as a whole.
int _backspacesFor(String text) {
  var count = 0;
  for (final character in text.characters) {
    final codes = character.runes;
    final emoji = codes.any((code) => code > 0xFFFF || code == 0xFE0F);
    count += emoji ? 1 : codes.length;
  }
  return count;
}
