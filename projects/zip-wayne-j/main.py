from displayInstructions import displayInstructions
from selectFile import selectFile
from generateHash import generateHash
from displayMenu import displayMenu
from compareHashes import compareHashes

def main():
    """Controls the execution of the File Integrity Monitor."""

    #Displays instructions
    displayInstructions()
    print()
   

    #Runs selectFile and generateHash functions
    file_path = selectFile()
    original_hash = generateHash(file_path)


    #Checks if hash was generated and loops if not
    while original_hash == None:
        file_path = selectFile()
        original_hash = generateHash(file_path)

    print("Baseline hash successfully generated!")


    #Runs displayMenu
    selection = displayMenu()


    #displayMenu options logic
    while selection != 3:
        if selection == 1:
            current_hash = generateHash(file_path)
            
            if current_hash != None:
                compareHashes(original_hash, current_hash)
        
        elif selection == 2:
            print(original_hash)

        selection = displayMenu()


if __name__ == "__main__":
    main()