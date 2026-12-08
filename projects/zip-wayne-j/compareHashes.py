def compareHashes(original_hash, current_hash):
    """Compares two hashes and reports whether they match."""

    #Compares original hash to the current hash and tells user if file has been modified or not
    if original_hash == current_hash:
        print("File has not been modified!")
    else:
        print("ALERT: File modification detected!")