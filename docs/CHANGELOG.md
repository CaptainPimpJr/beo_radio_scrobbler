### 2026-01-16
Added feature to love tracks on last.fm by turning volume up and down again within a short timeframe. Currently for testing each step can take one second. 

### 2026-01-20
Somehow uploaded scrobbles had casefold() (sort of lower()) attached to the string. Which leads to stupid looking tracks if you are very unique with your scrobble and nothing else is found. 
In addition, std out informed about debug all the time - and now it reflects the LOGLEVEL environment variable. 
Added WORKINGHOURS(_START & _END) environment variable. Inside workinghours, BeoRadioScrobbler checks every minute if radio is running. Outside workinghours window is extended to 30 min. I really do not know if this has any impact on energy saving or whatsoever, it might be obsolete and waste of code. But here we are.  Maybe one can make use of it...
If the format is not in HH:MM starting time is set to '06:00' and end of schedule is set to '23:00'.

### 2026-01-21
After reading more sorowly through pylast documentation and last.fm API documentation, I've decided that each scobble needs the flag `chosen_by_user` set to `False`.

### 2026-02-01
Checking if the device is running or the radio is active (when the device is turned on) needs try/except as well, there might be some errors in the stream leading to unhandled errors. 

### 2026-12-08
Since LAST.FM has changed the API use, detecting the last scrobble to prevent duplication is no longer possible. 
The procedure is improved to protect double scrobles by making use of a variable that holds the currently playing artist with song.  
In addition a environment variable (INTEGER) is introduced to make sure tracks are scrobbled after an amount of seconds stated in the variable. This protects tracks from being scrobled when stations are switched. Recommended time window 60 sec. But if the env is missing the old behaviour is still in place (0 sec).