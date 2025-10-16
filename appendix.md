# A. REMOVED FILES

### Apple

- Apple Media Services Information/Apple_Media_Services/Apple Music Activity/*
- Apple Media Services Information/Apple_Media_Services/Stores Activity/Apple TV and Podcast Information/*
- Apple Media Services Information/Apple_Media_Services/Stores Activity/Other Activity/...
- Apple Music Click Activity.csv
- App Store Click Activity.csv
- Campaign and Affiliate Clicks.csv
- iTunes Payment Stack - Activity.csv
- Payments Signup.csv
- Purchase Flow Events.csv
- Purchase Server Events.csv
- Redemption Click Activity.csv
- Subscription Click Activity.csv
- iCloud Bookmarks/iCloudUsageData Set1.csv
- iCloud Calendar and Reminders/*
- iCloud Drive/Drive/...
- all except: Drive Details.csv
- iCloud Photos/Photos/...
- all except: Photo Details.csv, Shared Library Details.csv
- iCloud Photos/Recently Deleted/*
- Other Data Part 2 of 5/MyDemo Information.csv
- Other Data Part 4 of 5/Apple Features Using iCloud/Health/*
- Wallet activity/*

### Facebook
- your_facebook_activity/facebook_gaming
- your_facebook_activity/facebook_marketplace
- your_facebook_activity/facebook_payments
- your_facebook_activity/fundraising
- your_facebook_activity/voting

### Google
- Assignments
- Calendar
- Chrome
- Gemini
- Google Business Profile
- Google Finance
- Google Meet
- Google Pay
- Google Play Movies & TV
- Google Shopping
- Google Store
- Google Workplace Marketplace
- Home App
- Tasks

### Instagram
- your_instagram_activity/avatars_store
- your_instagram_activity/monetization
- your_instagram_activity/subscriptions

### Snapchat
- html/*
- chat_media/*

### Discord — None


--- 

# B. PARSER UTILITIES

### B.1 Timestamp Regular Expressions

- "timestamp"
- "(?<!up)(?<!birth)date"
- "time(?!([\\s_-]?zone))"
- "(?<!per )(?<!birth)day"
- "create(d?)[\\s_-]?(at|on)?"
- "modified[\\s_-]?(at|on)?"
- "update(d?)[\\s_-]?(at|on)?"
- "last[\\s_-]?seen"
- "last[\\s_-]?updated"
- "last[\\s_-]?modified"
- "last[\\s_-]?dismissed"

## B.2 Target Attributes

### Apple
- Action Context
- Action Type
- Activity Type
- Dialog Title
- IP Network type
- Notification Sub Type
- Notification Type
- notificationEvents_Notification Type
- Schedule Type
- Title
- *.Access Type
- *.Application And User Activity
- *.Attachment Type
- *.Authentication Type
- *.Context
- *.Deleted State
- *.Event Type
- *.Event Type User Action
- *.Invite Type
- *.Schedule Type
- *.Type Of Action

### Discord
- destination_pane
- event_type

### Facebook
- account_accesses_v2.action
- account_activity_v2.action
- admin_records_v2.event
- attachments.data.life_event.title
- MAEntOFALaserData.Events (Events).Event
- Events.Event
- profile_updates_v2.title
- used_ip_address_v2.action

### Google
- Activity
- Activity Type
- Change Type
- Title

### Instagram
- account_history_account_active_status_changes.string_map_data.Activation Type.value
- account_history_account_privacy_history.title
- account_history_password_change_history.title
- profile_profile_change.title
- settings_notification_preferences.string_map_data.Type.value

### Snapchat
- Engagement.Event
- Interactions.App Interactions
- Interactions.Web Interactions
- My AI Content.Type
- Spotlight History.Action Type


## B.3 Nested JSON Transformation
Below is an excerpt from Snapchat’s file json/account.json in its original
form from the February data export, DFeb. Note that we have a list of dic-
tionaries nested within a dictionary. Our parser (§ 3.4) “explodes” this list
outwards into a records format (a list of one-dimensional dictionaries).
```json
{
    "Device Information": {
        "Make":"Apple",
        "Model ID":"iPhone11,8",
        "Model Name":"iPhone XR",
        "Language":"en",
        "OS Type":"iOS",
        "OS Version":"iOS 17.7.1",
        "Connection Type":"WIFI"
    },
    "Device History": [
        { 
            "Make":"Apple",
            "Model":"iPhone11,8",
            "Start Time":"2024-11-08 18:00:00 UTC",
            "Device Type":"PHONE"
        },
        { 
            "Make":"Apple",
            "Model":"iPhone9,3",
            "Start Time":"2025-01-21 17:00:00 UTC",
            "Device Type":"PHONE"
        }
    ]
}
```

This is the data structure after transformation:

```json
[
    {
        "Device Information.Make":"Apple",
        "Device Information.Model ID":"iPhone11,8",
        "Device Information.Model Name":"iPhone XR",
        "Device Information.Language":"en",
        "Device Information.OS Type":"iOS",
        "Device Information.OS Version":"iOS 17.7.1",
        "Device Information.Connection Type":"WIFI"
    },
    {
        "Device History.Make":"Apple",
        "Device History.Model":"iPhone11,8",
        "Device History.Start Time":"2024-11-08 18:00:00 UTC",
        "Device History.Device Type":"PHONE"
    },
    {
        "Device History.Make":"Apple",
        "Device History.Model":"iPhone9,3",
        "Device History.Start Time":"2025-01-21 17:00:00 UTC",
        "Device History.Device Type":"PHONE"
    }
]
```


## B.4 Applying D_Jan codes to D_Feb

In Section 3.4, we applied codes generated during qualitative content analysis from D_Jan to D_Feb by grouping syntactically similar elements with a general
heuristic. In the table below (Figure 8), we show how many groups in D_{Feb}
have no equivalent group in D_Jan. Across platforms, 133 of our 549 groups
remained unclassified, although 88 were due to small schema changes that
platforms rolled out within their export formats, primarily in Facebook and
Instagram, that we could automatically fix with minimal scripting. 


| Metric | Apple | Discord | Facebook | Google | Instagram | Snapchat | Total |
|--------|-------|---------|----------|--------|-----------|----------|-------|
| Unclassified elements | 147 | 16 | 502 | 17 | 25 | 13 | 720 |
| Total number of elements | 3348 | 5579 | 708 | 2633 | 260 | 138 | 12666 |
| % unclassified of total | 4.4% | 0.3% | 70.9% | 0.7% | 9.6% | 9.4% | 5.7% |
| Unclassified GROUPS of elements | 21 | 6 | 84 | 7 | 10 | 5 | 133 |
| Total number of GROUPS | 136 | 175 | 137 | 30 | 42 | 29 | 549 |
| % unclassified of total | 15.4% | 3.4% | 61.3% | 23.3% | 23.8% | 17.2% | 24.2% |
| Unclassified GROUPS due to new files | 0 | 0 | 5 | 4 | 2 | 2 | 13 |
| Unclassified GROUPS due to schema change | 7 | 0 | 70 | 1 | 8 | 2 | 88 |
| Unclassified GROUPS due to new key-category attribute tuples | 14 | 6 | 9 | 2 | 0 | 1 | 32 |


Caption: Number and proportion of unclassified elements and groups of elements in D_Feb – After applying codes from D_Jan to D_Feb during our pre-processing pipeline in Section 3.4.



# C. IMPORTANT FILES IN DATA EXPORTS
Information that will be relevant for account compromise investigation is
spread across different files in Data exports. These files are named and for-
matted in disparate fashion in different services. We log the path of the files
in the data exports that contain relevant authentication-related information
in Fig. 9.

Apple 
- Apple ID account and device information/Apple ID Device Information.csv
- Apple ID account and device information/Apple ID SignOn Information.csv
- Devices Registered with Apple Messaging.json
- Other Data Part 4 of 5/iCloudUsageData Set1.csv
Discord 
- account/user.json
- activity/*/events-2025-00000-of-00001.json
Facebook 
- security_and_login_information/account_activity.json
- security_and_login_information/information_about_your_last_login.json
- security_and_login_information/ip_address_activity.json
- security_and_login_information/login_protection_data.json
- security_and_login_information/logins_and_logouts.json
- security_and_login_information/mobile_devices.json
- security_and_login_information/recognized_devices.json
- security_and_login_information/record_details.json
- security_and_login_information/where_you're_logged_in.json
- personal_information/profile_information/your_devices.json
Google 
- Access Log Activity/Devices - A list of devices (i.e. Nest, Pixel, iPh.csv
- Google Account/bob.researcher24.SubscriberInfo.html
- Access Log Activity /Activities - A list of Google services accessed by.csv
Instagram 
- personal_information/device_information/devices.json
- security_and_login_information/login_and_profile_creation/login_activity.json
Snapchat 
- json/account.json