import 'package:flutter/widgets.dart';
import 'package:flutter_hbb/models/soft_keyboard_utils.dart';
import 'package:flutter_test/flutter_test.dart';

const _filler = 1024;

/// The text field of the phone after [text] was typed into it.
String _field(String text) => '1' * _filler + text;

/// One backspace on the other computer: one character, or one whole emoji.
String _backspace(String text) {
  final last = text.characters.last;
  final emoji = last.runes.any((r) => r > 0xFFFF || r == 0xFE0F);
  final cut = emoji ? last : String.fromCharCode(last.runes.last);
  return text.substring(0, text.length - cut.length);
}

/// Plays every change of the text field on the other computer. Text that was
/// there before shows when too much is deleted.
String _remote(List<String> fields, {String there = 'before '}) {
  var old = _field('');
  for (final field in fields) {
    final edit = softKeyboardEdit(old, field, filler: _filler);
    for (var i = 0; i < edit.backspaces; ++i) {
      there = _backspace(there);
    }
    there += edit.text;
    old = edit.restart ? _field('') : field;
  }
  return there;
}

String _typed(List<String> texts) => _remote(texts.map(_field).toList());

void main() {
  group('softKeyboardEdit, works without comparing letters', () {
    test('letter by letter', () {
      expect(_typed(['h', 'he', 'hel', 'hell', 'hello', 'hello ']),
          'before hello ');
    });

    test('a suggestion that completes the word', () {
      expect(_typed(['tha', 'thanks ']), 'before thanks ');
      expect(_typed(['תוד', 'תודה ']), 'before תודה ');
    });

    test('a whole word at once, and an empty field', () {
      expect(_typed(['keyboard']), 'before keyboard');
      final edit = softKeyboardEdit('', 'שלום עולם', filler: _filler);
      expect([edit.backspaces, edit.text], [0, 'שלום עולם']);
    });

    test('backspace on a typed letter, and on text that was there before', () {
      expect(_typed(['hello', 'hell']), 'before hell');
      expect(_remote(['1' * (_filler - 1)]), 'before');
    });

    test('backspace on one emoji and on one vowel point', () {
      expect(_typed(['hi \u{1F44D}\u{1F3FD}', 'hi ']), 'before hi ');
      expect(_typed(['\u05E9\u05B8', '\u05E9']), 'before \u05E9');
    });
  });

  group('softKeyboardEdit, letters that were typed are replaced', () {
    test('by a longer word', () {
      expect(_typed(['helo', 'hello']), 'before hello');
      expect(_typed(['helo', 'hello ']), 'before hello ');
    });

    test('by a word of the same length', () {
      expect(_typed(['teh', 'the']), 'before the');
      expect(_typed(['\u{1F600}', '\u{1F601}']), 'before \u{1F601}');
    });

    test('by a shorter word', () {
      expect(_typed(['helllo', 'help']), 'before help');
    });

    test('Hebrew with a replaced letter', () {
      expect(_typed(['שלמו', 'שלום']), 'before שלום');
      expect(_typed(['שלון', 'שלום']), 'before שלום');
      expect(_typed(['תודא', 'תודה ']), 'before תודה ');
    });

    test('a letter deleted or added in the middle', () {
      expect(_typed(['helllo world', 'hello world']), 'before hello world');
      expect(_typed(['helo', 'hello']), 'before hello');
    });

    test('several letters deleted at once', () {
      expect(_typed(['hello world', 'hello ']), 'before hello ');
    });
  });

  group('softKeyboardEdit, the filler is never sent and never counted', () {
    test('the keyboard deletes the filler together with the typed word', () {
      expect(_remote([_field('hello'), '']), 'before ');
    });

    test('the keyboard deletes the whole filler: one backspace', () {
      expect(_remote(['']), 'before');
    });

    test('a letter typed after the caret was moved into the filler', () {
      expect(_remote(['1' * 500 + 'a' + '1' * 524]), 'before a');
      expect(_remote([_field('hi'), '1' * 500 + 'a' + '1' * 524 + 'hi']),
          'before hia');
      expect(_remote([_field('hi'), '1' * (_filler - 1) + 'hi']), 'before h');
    });

    test('a typed 1 is a letter like any other', () {
      expect(_typed(['1', '11', '112', '113']), 'before 113');
    });
  });
}
