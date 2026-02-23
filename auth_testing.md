# Auth Testing Playbook for MediScribe AI

## Step 1: Create Test User & Session
```bash
mongosh --eval "
use('test_database');
var userId = 'test-user-' + Date.now();
var sessionToken = 'test_session_' + Date.now();
db.users.insertOne({
  user_id: userId,
  email: 'test.user.' + Date.now() + '@example.com',
  name: 'Dr. Test User',
  password_hash: '',
  role: 'doctor',
  specialty: 'General Medicine',
  language_preference: 'en',
  picture: null,
  created_at: new Date().toISOString()
});
db.user_sessions.insertOne({
  user_id: userId,
  session_token: sessionToken,
  expires_at: new Date(Date.now() + 7*24*60*60*1000),
  created_at: new Date().toISOString()
});
print('Session token: ' + sessionToken);
print('User ID: ' + userId);
"
```

## Step 2: Test Backend API
```bash
# Test auth endpoint
curl -X GET "https://doctor-voice-notes-1.preview.emergentagent.com/api/auth/me" \
  -H "Authorization: Bearer YOUR_SESSION_TOKEN"

# Test patients CRUD
curl -X POST "https://doctor-voice-notes-1.preview.emergentagent.com/api/patients" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_SESSION_TOKEN" \
  -d '{"name": "Test Patient", "age": 30, "gender": "Male"}'

curl -X GET "https://doctor-voice-notes-1.preview.emergentagent.com/api/patients" \
  -H "Authorization: Bearer YOUR_SESSION_TOKEN"

# Test dashboard
curl -X GET "https://doctor-voice-notes-1.preview.emergentagent.com/api/dashboard/stats" \
  -H "Authorization: Bearer YOUR_SESSION_TOKEN"
```

## Step 3: Browser Testing
```javascript
await page.context.add_cookies([{
    "name": "session_token",
    "value": "YOUR_SESSION_TOKEN",
    "domain": "doctor-voice-notes-1.preview.emergentagent.com",
    "path": "/",
    "httpOnly": true,
    "secure": true,
    "sameSite": "None"
}]);
await page.goto("https://doctor-voice-notes-1.preview.emergentagent.com");
```
