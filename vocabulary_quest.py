import os
import time

from google import genai
from database import create_tables, save_vocabulary, save_score, get_all_quizzes, get_words


#MODEL_AI = "gemini-3.8-flash"
MODEL_AI = "gemini-3.5-flash-lite"
MAX_ATTEMPTS = 3  # number of times to retry if Gemini is busy
RETRY_WAIT = 3  # seconds to wait before retrying if Gemini is busy

LANGUAGES = [ "French", "Italian", "Japanese", "Spanish"]
TOPICS = ["Food", "School", "Travel", "Everyday Conversations"]

# Number of vocabulary words to request from Gemini
NUM_WORDS = 10

# Number of quiz questions to request from Gemini (the assignment requires at least 5)
NUM_QUESTIONS = 5

# Letters used to label the answer choices
CHOICE_LETTERS = ["A", "B", "C", "D"]

def ask_gemini(client, prompt):
    """
    Send a prompt to Gemini and return its text reply.

    If Gemini is temporarily busy (503 error), wait and try again,
    up to 3 attempts in total.

    Args:
        client (genai.Client): the Gemini API client.
        prompt (str): the text to send to Gemini.

    Returns:
        str: Gemini's reply.
    """
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = client.models.generate_content(model=MODEL_AI, contents=prompt)
            return response.text
        except Exception as error:
            if "503" in str(error) and attempt < MAX_ATTEMPTS:
                print(f"Gemini is busy, retrying in {RETRY_WAIT} seconds...")
                time.sleep(RETRY_WAIT)
            else:
                raise   # give up and let main() show the error


def build_quiz_prompt(vocab_list, language):
    """
    Build the prompt asking Gemini for a multiple-choice quiz.

    Args:
        vocab_list (list): the word dictionaries from Part 1.
        language (str): the language being learned.

    Returns:
        str: the prompt text.
    """
    # Make a simple list of the words, e.g. "la manzana = the apple"
    word_lines = ""
    for entry in vocab_list:
        word_lines += f"{entry['word']} = {entry['translation']}\n"

    return (
        f"Create a {NUM_QUESTIONS}-question multiple-choice quiz for a user "
        f"learning these {language} words:{word_lines}\n"
        "Mix these question types:\n"
        "- Select the correct English translation of a word.\n"
        f"- Identify the {language} word that completes a sentence.\n"
        "- Match a word with its meaning.\n"
        "Each question must have 4 choices and only one correct answer.\n"
        "Write exactly one question per line, in this format, with no other text:\n"
        "question | choice A | choice B | choice C | choice D | correct letter"
    )

def build_vocab_prompt(language, topic):
    """
    Build the text prompt that is sent to Gemini.

    We ask Gemini to answer ONLY with JSON so Python can easily turn the
    response into a list of dictionaries.

    Args:
        language (str): the language the user wants to learn.
        topic (str): the vocabulary topic.

    Returns:
        str: the prompt text.
    """
    return (
        f"Generate {NUM_WORDS} {language} vocabulary words related to '{topic}'.\n"
        "Write exactly one word per line, in this format, with no extra or other text:\n"
        "word | English translation | sentence using the word | English translation of the sentence"
    )

def calculate_score(quiz, user_answers):
    """
    Count how many of the user's answers are correct.

    Args:
        quiz (list): the list of question dictionaries.
        user_answers (list): the user's answer letters.

    Returns:
        int: the number of correct answers.
    """
    score = 0
    # Use the same index i to get question i and the user's answer to question i
    for i in range(len(quiz)):
        correct_answer = quiz[i]["answer"]
        if user_answers[i] == correct_answer:
            score += 1

    return score

def format_question(number, question):
    """
    Turn one quiz question into display text with lettered choices.

    Args:
        number (int): the question number shown to the user.
        question (dict): one question dictionary.

    Returns:
        str: the question and its choices, one per line.
    """
    lines = [f"{number}. {question['question']}"]

    # i goes 0, 1, 2, 3 -> use it to get the matching letter and choice
    for i in range(len(question["choices"])):
        letter = CHOICE_LETTERS[i]
        choice = question["choices"][i]
        lines.append(f"   {letter}) {choice}")

    return "\n".join(lines)

def format_results(quiz, user_answers, score):
    """
    Build the results text: each question's correct answer and the final score.

    Args:
        quiz (list): the list of question dictionaries.
        user_answers (list): the user's answer letters.
        score (int): the number of correct answers.

    Returns:
        str: the results text.
    """
    lines = ["--- Quiz Results ---"]
    for i in range(len(quiz)):
        number = i + 1                          # questions are numbered from 1
        user_answer = user_answers[i]
        correct_letter = quiz[i]["answer"]

        # Convert the letter to a list index: A -> 0, B -> 1, ...
        correct_index = CHOICE_LETTERS.index(correct_letter)
        correct_text = quiz[i]["choices"][correct_index]

        if user_answer == correct_letter:
            lines.append(f"{number}. Correct! {correct_letter}) {correct_text}")
        else:
            lines.append(
                f"{number}. Incorrect. You answered {user_answer}. "
                f"Correct answer: {correct_letter}) {correct_text}"
            )

    percent = score / len(quiz) * 100
    lines.append(f"\nFinal score: {score}/{len(quiz)} ({percent:.0f}%)")
    return "\n".join(lines)

def format_saved_quizzes(saved_quizzes):
    """
    Build a string showing all saved quizzes in a readable format.

    Args:
        quizzes (list): a list of quiz dictionaries.

    Returns:
        str: the formatted list of saved quizzes.
    """
    if len(saved_quizzes) == 0:
        return "No saved results yet. Learn some words first!"

    lines = ["--- Saved Results ---"]
    for i in range(len(saved_quizzes)):
        saved_quiz = saved_quizzes[i]

        # A saved quiz has no score if the user skipped the quiz
        if saved_quiz["score"] is None:
            score_text = "no quiz taken"
        else:
            score_text = f"score {saved_quiz['score']}/{NUM_QUESTIONS}"

        lines.append(
            f"{i + 1}. {saved_quiz['date']}  {saved_quiz['language']} - "
            f"{saved_quiz['topic']}  ({score_text})"
        )
    return "\n".join(lines)
    

def format_vocabulary(vocab_list, language):
    """
    Turn the vocabulary list into a nicely formatted string for display.

    Returning a string (instead of printing directly) lets us reuse this
    function later in the GUI (Part 4).

    Args:
        vocab_list (list): list of word dictionaries.
        language (str): the language name, used in the labels.

    Returns:
        str: the formatted vocabulary text.
    """
    lines = []
    for number, entry in enumerate(vocab_list, start=1):
        lines.append(f"{number}. {entry['word']}  =  {entry['translation']}")
        lines.append(f"   {language}: {entry['sentence']}")
        lines.append(f"   English: {entry['sentence_translation']}")
        lines.append("")  # blank line between words
    return "\n".join(lines)

def generate_quiz(client, vocab_list, language):
    """
    Ask Gemini to write a quiz based on the vocabulary words.  Raise an error if the number of usable questions is less than NUM_QUESTIONS.

    Args:
        client (genai.Client): the Gemini API client.
        vocab_list (list): the word dictionaries from Part 1.
        language (str): the language being learned.

    Returns:
        list: a list of question dictionaries (see parse_quiz_response).
    """

    prompt = build_quiz_prompt(vocab_list, language)
    response_text = ask_gemini(client, prompt)
    
    #print(f"Gemini returned {len(response_text.splitlines())} lines of text.") 
    #print(f"Gemini's raw response:\n{response_text}\n")  # debug: show Gemini's reply
    
    quiz = parse_quiz_response(response_text)

    if len(quiz) < NUM_QUESTIONS:
        raise ValueError(f"Gemini only returned {len(quiz)} usable quiz questions.")

    return quiz[:NUM_QUESTIONS]   # keep exactly NUM_QUESTIONS questions

def generate_vocabulary(client, language, topic):
    """
    Ask Gemini for vocabulary words on a topic and return them as a list.

    Args:
        client (genai.Client): the Gemini API client.
        language (str): the language to learn.
        topic (str): the vocabulary topic.

    Returns:
        list: a list of word dictionaries (see parse_vocab_response).
    """

    prompt = build_vocab_prompt(language, topic)
    response_text = ask_gemini(client, prompt)
   
    # ----- debug statements to show the raw response from Gemini -------------
    # print(f"Gemini returned {len(response_text.splitlines())} lines of text.")
    # print(f"Gemini's raw response:\n{response_text}\n")  
    # ----- debug --------------------------------------------------------------
    
    return parse_vocab_response(response_text)

def get_answer_letter():
    """
    Ask the user for an answer and keep asking until it is A, B, C, or D.

    Returns:
        str: the user's answer as an uppercase letter.
    """

    while True:
        answer = input("Your answer (A-D): ").strip().upper()
        if answer in CHOICE_LETTERS:
            return answer
        print("Please enter A, B, C, or D.")

def get_client():
    """
    Create and return a Gemini API client. The API key is read from the GEMINI_API_KEY environment variable
    so the key will not be shown directly in the source code for security reasons.

    Return:
        genai.Client: a client connected to the Gemini API.
    """

    api_key = os.environ.get("GEMINI-API_KEY")
    
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is not set. Please set it in your environment variables"
        )
    
    return genai.Client(api_key=api_key)

def get_user_selection(prompt, options):
    """
    Show a numbered menu and let the user pick an option. The user can enter the number of an option, or type their own
    choice (for example, a language that is not in the list).

    Args:
        prompt (str): the question to show the user.
        options (list): the menu choices to display.

    Returns:
        str: the chosen option, capitalized.
    """

    # Display each option with a number in front, starting with 1
    print(prompt)
    for number, option in enumerate(options, start=1):
        print(f"  {number}. {option}")
   
    while True:
        #choice = input("> ")
        choice = input("Please enter a number: ")
        choice = choice.strip()   # remove spaces at the start and end

        if choice == "":
            print("Please enter a value.")
        elif choice.isdigit():
            # The user typed a number: check it is in the menu
            number = int(choice)
            if number > 0 and number <= len(options):
                return options[number - 1].title()   # lists start at index 0
            print(f"Please enter a number from 1 to {len(options)}.")
        else:
            # The user typed their own choice
            return choice.title()
        
def learn_and_quiz():
    """
    Run the full process of learning vocabulary and taking a quiz. This function is called when the user chooses option 1
    from the main menu.  Raises an error when the Gemini API fails to generate the number of questions required for the quiz.
    """

    language = get_user_selection("What language would you like to learn?", LANGUAGES)
      
    topic = get_user_selection("\nChoose a topic:", TOPICS)
        
    print(f"\nGenerating {NUM_WORDS} {language} words about '{topic}'... please wait.\n")

    try:
        client = get_client()
        vocab_list = generate_vocabulary(client, language, topic)
    except Exception as error:
        print(f"Sorry, something went wrong: {error}")
        return

    print(f"--- {language} Vocabulary: {topic} ---\n")
    print(format_vocabulary(vocab_list, language))

    quiz_id = save_vocabulary(language, topic, vocab_list)

    
    answer = ""
    while answer.lower() not in ["y", "yes", "n", "no"]:
        answer = input("\nWould you like to take a quiz on this vocabulary? (y/n): ").strip()
        if answer.lower() not in ["y", "yes", "n", "no"]:
            print("Please enter 'y' for yes or 'n' for no.")

    if answer.lower() in ["n", "no"]:
        print("You chose not to take the quiz. Returning to the main menu.")
        return
    
    print("\nCreating your quiz... please wait.\n")

    try:
        # quiz is a list of question dictionaries, each with 'question', 'choices', and 'answer'
        quiz = generate_quiz(client, vocab_list, language)
    except Exception as error:
        print(f"Sorry, something went wrong: {error}")
        return

    # user_answers is a list of the user's answer letters, in the same order as the questions
    user_answers = take_quiz(quiz)
    
    # Calculate the score based on the user's answers and the correct answers in the quiz.
    score = calculate_score(quiz, user_answers)
    print(format_results(quiz, user_answers, score))

    save_score(quiz_id, score)
    print("Your quiz results have been saved. Returning to the main menu.")


def parse_quiz_response(response_text):
    """
    Convert Gemini's pipe-separated quiz lines into a list of question dictionaries.

    Args:
        response_text (str): the raw text returned by Gemini.

    Returns:
        list: a list of dictionaries, each with the keys
              'question' (str), 'choices' (list of 4 str), and 'answer' (str letter).
    """
    quiz = []

    # Go through the response text line by line, parse each line and skip any lines that do not have exactly 6 parts
    # e.g.: "question|choice1|choice2|choice3|choice4|answer"
    for line in response_text.splitlines():   
        parts = line.split("|")
        if len(parts) != 6:                    
            continue

        answer = parts[5].strip().upper()      # e.g. "b" becomes "B"
        if answer not in CHOICE_LETTERS:       # skip a line with a bad answer letter
            continue

        question = {
            "question": parts[0].strip(),
            "choices": [parts[1].strip(), parts[2].strip(), parts[3].strip(), parts[4].strip()],
            "answer": answer,
        }
        quiz.append(question)

    return quiz

def parse_vocab_response(response_text):
    """

    Args:
        response_text (str): the raw text returned by Gemini.

    Returns:
        list: a list of dictionaries, each with the keys 'word' (str), 'translation' (str), 'sentence' (str), 
        and 'sentence_translation' (str).
    """

    vocab_list = []

    # parse each line of the response text into a word dictionary. Go through the text one line at a time, break it into parts at each |,
    # and skip any lines that do not have exactly 4 parts format asked to Gemini.
    # e.g.: "word|translation|sentence|sentence_translation"
    for line in response_text.splitlines():     
        parts = line.split("|")                 
        if len(parts) != 4:                     
            continue

        word_entry = {
            "word": parts[0].strip(),
            "translation": parts[1].strip(),
            "sentence": parts[2].strip(),
            "sentence_translation": parts[3].strip(),
        }
        vocab_list.append(word_entry)

    return vocab_list

def review_saved_results():
    """
    Show the user a list of saved quizzes and let them review the vocabulary and results. This function is called when
    a user chooses option 2 from the main menu.
    """

    saved_quizzes = get_all_quizzes()
    print(format_saved_quizzes(saved_quizzes))
    if len(saved_quizzes) == 0:
        return

    while True:
        choice = input("\nEnter the number of a quiz to review, or 'q' to return to the main menu: ").strip()
        if choice.lower() == 'q':
            return
        elif choice.isdigit() and int(choice) > 0 and int(choice) <= len(saved_quizzes):
            saved_quiz = saved_quizzes[int(choice) - 1]   # lists start at index 0
            vocab_list = get_words(saved_quiz["id"])
            print(f"\n--- {saved_quiz['language']} Vocabulary: {saved_quiz['topic']} ---\n")
            print(format_vocabulary(vocab_list, saved_quiz["language"]))
        else:
            print(f"Please enter a number from 1 to {len(saved_quizzes)}.")


def take_quiz(quiz):
    """
    Show each question and collect the user's answers.

    Args:
        quiz (list): the list of question dictionaries.

    Returns:
        list: the user's answer letters, in the same order as the questions.
    """
    # Initialize an empty list to store the user's answers.
    user_answers = []

    # Loop through each question in the quiz, display it, and collect the user's answer.
    for number, question in enumerate(quiz, start=1):
        print(format_question(number, question))
        user_answers.append(get_answer_letter())
        print()   # blank line between questions
    return user_answers


def main():
    """
    Show the main menu and run the option the user chooses, until they quit.
    """
    create_tables()   # make sure the database tables exist
    print("=== Welcome to Vocabulary Quest ===")

    while True:
        print("\nMain Menu:")
        print("1. Learn vocabulary in a new language and take a quiz")
        print("2. Review saved vocabulary and quiz results")
        print("3. Quit")

        choice = input("Please enter a number: ").strip()

        if choice == "1":
            learn_and_quiz()
        elif choice == "2":
            review_saved_results()
        elif choice == "3":
            print("Goodbye!")
            break
        else:
            print("Invalid choice. Please enter 1, 2, or 3.")

    
if __name__ == "__main__":
    main()

