def displayMenu():
    """Displays menu options and returns a validated selection."""
    
    #Displays menu options
    print("1. Scan File")
    print("2. View original hash")
    print("3. Exit")
    print()

    #Get users option input
    user_input = input("Please select an option 1-3: ")
    print()
    
    #Validates whether users choice was between 1-3
    while user_input != "1" and user_input != "2" and user_input != "3":
        print("Please select 1,2 or 3")
        user_input = input("Please select an option 1-3")
    
    #Returns user choice
    return int(user_input)