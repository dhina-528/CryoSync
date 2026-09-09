import urllib.request
import json
import sys

# Color codes for terminal output
GREEN = '\033[92m'
RED = '\033[91m'
RESET = '\033[0m'

url = 'http://127.0.0.1:5000/api/chat'

def test_chat(message, expected_keywords):
    print(f"Testing message: '{message}'")
    try:
        data = json.dumps({'message': message}).encode('utf-8')
        req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'})
        
        with urllib.request.urlopen(req) as response:
            if response.status == 200:
                body = response.read().decode('utf-8')
                json_response = json.loads(body)
                reply = json_response.get('response', '')
                print(f"  Response: {reply}")
                
                # Check if any expected keyword is in the response
                passed = any(k.lower() in reply.lower() for k in expected_keywords)
                
                if passed:
                    print(f"  Result: {GREEN}PASS{RESET}\n")
                    return True
                else:
                    print(f"  Result: {RED}FAIL{RESET} (Expected keywords: {expected_keywords})\n")
                    return False
            else:
                print(f"  Result: {RED}FAIL{RESET} (Status code: {response.status})\n")
                return False
    except Exception as e:
        print(f"  Result: {RED}ERROR{RESET} ({e})\n")
        return False

# Run tests
print("--- Starting Chatbot Verification (urllib) ---\n")
results = []
results.append(test_chat("Hello", ["Hello", "Hi"]))
results.append(test_chat("What are the upcoming events?", ["events", "upcoming"]))
results.append(test_chat("How do I register?", ["register", "Dashboard"]))
results.append(test_chat("Tell me about the schedule", ["schedule", "time", "date"]))

if all(results):
    print(f"{GREEN}ALL TESTS PASSED{RESET}")
else:
    print(f"{RED}SOME TESTS FAILED{RESET}")
