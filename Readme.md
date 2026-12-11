**Author:** Harry Satyadi\
**Date:**   12/10/26

# Vocabulary Quest

Vocabulary Quest is a Python application that uses the Google Gemini API to help
users learn new vocabulary in a language of their choice.

## Demo Video


https://github.com/user-attachments/assets/860a9c40-acac-443f-b792-dd2925ae4a35


## Features

- **Learn new words:** choose a language and topic, and Gemini generates 10 vocabulary
  words, each with its English translation, an example sentence, and the sentence's
  English translation.
- **Take a quiz:** Gemini creates a 5-question multiple-choice quiz from the words.
  Python checks the answers and calculates the score.
- **Save your results:** the language, topic, words, and quiz score are saved in a
  SQLite database, and you can review past results at any time.
- **Graphical interface:** a tkinter window for all of the above.

## Files

| File | Description |
|---|---|
| `vocabulary_quest.py` | Gemini API code, vocabulary and quiz functions, and the console version |
| `database.py` | SQLite functions for saving and loading results |
| `vocabulary_quest_gui.py` | The tkinter graphical user interface |

## Setup

1. Install Python 3 and the Gemini SDK:
   ```
   python -m pip install google-genai
   ```
2. Get a Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey).
3. Save the key in an environment variable named `GEMINI_API_KEY`:
   - Windows (PowerShell): `setx GEMINI_API_KEY "your-key-here"`
   
 
## How to Run

GUI version:
```
python vocabulary_quest_gui.py
```

Console version:
```
python vocabulary_quest.py
```

The database file `vocabulary_quest.db` is created automatically the first time
the program runs.

