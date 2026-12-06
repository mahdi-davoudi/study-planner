# Study Planner

**Study Planner** is an Android application for planning, recording, and reviewing study activities. It combines subject management, study-time tracking, goals, progress analytics, reports, and account-based synchronization.

The Android application is built with **Python and Flet**, with **Flutter/Dart** components for Android-native integrations. It uses local SQLite storage for offline-first operation and a Python API server for account services, synchronization, and subscription verification.

## Screenshots

The following screenshots show the main parts of the Android application.

<table>
  <tr>
    <td align="center" width="50%">
      <img src="images/dashboard.jpg" width="240" alt="Study Planner dashboard and study goals">
      <br><strong>Dashboard and study goals</strong>
    </td>
    <td align="center" width="50%">
      <img src="images/study-timer.jpg" width="240" alt="Study timer screen">
      <br><strong>Study timer</strong>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="images/reports.jpg" width="240" alt="Study reports screen">
      <br><strong>Study reports</strong>
    </td>
    <td align="center" width="50%">
      <img src="images/profile.jpg" width="240" alt="User profile and Premium subscription status">
      <br><strong>Profile and subscription status</strong>
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <img src="images/premium-plan.jpg" width="240" alt="Premium plan and its benefits">
      <br><strong>Premium plan</strong>
    </td>
    <td align="center" width="50%">
      <img src="images/settings.jpg" width="240" alt="Application settings and daily reminder">
      <br><strong>Settings and daily reminder</strong>
    </td>
  </tr>
  <tr>
    <td align="center" colspan="2">
      <img src="images/pdf-report.jpg" width="280" alt="Sample Persian PDF study report">
      <br><strong>Sample PDF study report</strong>
    </td>
  </tr>
</table>

## Features

### Study management
- Manage study subjects.
- Record study time by subject and date.
- Use the study timer to start, pause, resume, stop, and save a session.
- Review, edit, and delete recorded study sessions.
- Set daily, weekly, and monthly study goals.
- Track study activity through the activity heatmap and study streak.

### Progress and reports
- View study statistics for available reporting periods, including today, the last 7 days, the last 30 days, the current month, the current year, and all time.
- Review weekly goal achievement and study progress.
- Compare time spent on different subjects.
- Premium users can download PDF reports, including subject distribution and study-time charts.

### Offline-first storage and synchronization
- Store study data locally in **SQLite** so core study activities remain available offline.
- When signed in, synchronize supported local changes with the Study Planner server when an internet connection is available.
- Resume synchronization when connectivity returns.
- Keep account data associated with the signed-in user.

### Accounts and services
- Phone-number-based account registration and sign-in using SMS verification.
- Server-backed account and subscription status.
- Firebase Cloud Messaging push notification support.
- In-app support and ticket functionality.

### Free and Premium plans
- The Free plan includes core study management features and supports up to **8 subjects**.
- Premium unlocks additional capabilities, including more than 8 subjects, PDF reports, advanced reporting periods, charts, and the activity heatmap.
- Premium is a **30-day, non-auto-renewing subscription**.

### Myket in-app purchases
- In-app purchases are handled through **Myket**.
- Purchase information is sent to the server for verification before Premium access is activated.
- Subscription status is checked through the server rather than relying only on a local flag.

## Technology stack

| Layer | Technology |
|---|---|
| Main application language | Python |
| UI framework | Flet |
| Android runtime and native integrations | Flutter / Dart |
| Local database | SQLite |
| Backend | Python |
| App-server communication | REST API over HTTPS |
| SMS verification | MeliPayamak |
| Push notifications | Firebase Cloud Messaging |
| In-app billing | Myket IAP |
| Android build automation | GitHub Actions |

## Architecture overview

```text
┌──────────────────────────────────────────┐
│          Study Planner Android           │
│                                          │
│  Python + Flet                           │
│  ├── Study and subject management        │
│  ├── Timer, goals and calendar           │
│  ├── Statistics and reports              │
│  └── Account and subscription interface  │
│                                          │
│  Flutter / Dart native integrations      │
│  ├── Myket in-app billing                │
│  └── Android notification integrations   │
└────────────────────┬─────────────────────┘
                     │ HTTPS / REST API
                     ▼
┌──────────────────────────────────────────┐
│             Study Planner API            │
│                                          │
│  ├── User authentication                 │
│  ├── Study-data synchronization          │
│  ├── Subscription verification           │
│  └── Account and support services        │
└──────────────────────────────────────────┘

        Local SQLite storage on device
        supports offline-first study use.
```

## Build the Android APK

The recommended release process uses the repository's **GitHub Actions** workflow.

1. Open the repository on GitHub.
2. Select **Actions**.
3. Open the Android APK build workflow.
4. Run the workflow for the intended branch.
5. When the workflow succeeds, download the signed APK from its workflow artifacts.

The workflow prepares the Flet/Flutter Android project, applies the required Android integrations, builds the release APK, and signs it using the configured release-signing credentials.

### Local build

If the required Python, Flet, Flutter, JDK, and Android SDK versions are installed and configured, build from the application project directory:

```bash
flet build apk -v
```

The CI workflow is preferred for release builds because it uses the repository's configured Android dependencies and signing setup.

### Release signing and app updates

- The Android package ID is `com.mahdi.study_planner`.
- Increase Android `versionCode` for every new release.
- To install an update over an existing installation, the new APK must be signed with the same release key as the installed APK.
- Keep keystore files, signing passwords, private API credentials, and Myket access tokens in GitHub Actions Secrets or the server environment. Do not commit them to the repository.

## Myket purchase flow

The Premium purchase flow uses the Myket Android billing integration.

1. The app initializes the Myket billing connection.
2. The app requests the Premium product and starts the purchase flow.
3. Purchase details are sent to the Study Planner API.
4. The server verifies the purchase before activating the subscription.
5. Premium access is time-limited to 30 days and is not automatically renewed.

The server-side verification step is important: the app should not activate a paid subscription solely because of a client-side success message.

## Data and privacy notes

- Study activity is stored locally in the app's SQLite database.
- When the user is signed in and a network connection is available, supported data is synchronized with the server.
- Authentication and subscription status are handled by the backend.
- Never place private server tokens, Myket access tokens, signing credentials, or service-account files in the Android app or public repository.

## Troubleshooting

- **Build fails while resolving Android dependencies:** inspect the first Gradle dependency-resolution error in the GitHub Actions log. Later errors may be consequences of the first failure.
- **APK cannot update an existing installation:** verify that the package ID is unchanged, `versionCode` has increased, and the same release signing key was used.
- **Premium does not appear after purchase:** check the Myket purchase result and the server-side verification response. The app must obtain the subscription status from the API.
- **Study data does not synchronize:** check the device's network connection, account authentication, and the API response. Local study data should remain available while offline.
- **Push notifications do not arrive:** check notification permission on Android, Firebase configuration, and the device's battery/background restrictions.

## Project status

Study Planner is under active development. The Android app, backend services, offline-first data handling, account services, and Myket Premium purchase flow are developed and tested together. Features and implementation details may evolve between releases.
