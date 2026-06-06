s = server
c = client
c2s = client to server message
s2c = server to client message

# Website communication using websockets
1. s2c heartbeat message, c2s ack message
2. User clicks button - c2s action message, s2c ack message, c waits for response (generates ID and tracks), s responds with action result
3. User executes script - c2s action_execute message containing intent id, s uses action json file to read setup and executes specified script, waits for output, s2c message with output to the user - user receives an output view with result

# MongoDB communcation using fastapi
CRUD operations handled by API calls
