import hashlib

def generateHash(file_path):
    """Generates and returns a SHA-256 hash or None if a file access error occurs."""

    #Hash error handling
    try:

        #Reads files and generates hash
        with open (file_path, 'rb') as reader:
            contents = reader.read()
            hashfile =  hashlib.sha256(contents)
            returnhash = hashfile.hexdigest()
        return returnhash 
    
    except OSError as error:
        print("Hash was not generated")
        return None