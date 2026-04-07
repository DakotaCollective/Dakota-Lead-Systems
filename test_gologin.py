from gologin import GoLogin

gl = GoLogin({
    "token": "TOKEN",
    "profile_id": "PROFILE_ID"
})

print("Starting...")
addr = gl.start()
print("CDP:", addr)

gl.stop()
print("Done")