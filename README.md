# Wordle app - using flask

## Description 
This is a simple python app written using the flask framework. It is a wordle game app, which is a word guessing game. 
Players can try to guess the word and the game will highlight each letter based on whether they are present in the target word (grey colour), 
part of the target word but in the wrong place (orange colour), or in the correct place in the word(green colour). 

## Installation
1. Clone the repo (specifically this branch 'guessing_game/dhanwanth')
2. Ensure you have these installed (Flask, Flask-SQLAlchemy, Flask-Login, python-dotenv)
3. Run the db_seed.py file first. This will create and populate the database with 20 words and also create the admin login
4. After this just run the app.py file, and the site should be up on port 5000
