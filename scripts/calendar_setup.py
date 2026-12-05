"""Authorize only app-created calendars; keep OAuth client and token files private."""
import argparse,json
from pathlib import Path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from env_support import ROOT,settings
from set_credential import save_value

SCOPES=['https://www.googleapis.com/auth/calendar.app.created']

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['authorize','verify'])
    action=p.parse_args().action
    e=settings();client=ROOT/e['GOOGLE_OAUTH_CLIENT_FILE'];token=ROOT/e['GOOGLE_OAUTH_TOKEN_FILE']
    if not client.is_file():raise SystemExit('Google desktop OAuth client file is not installed yet.')
    credentials=Credentials.from_authorized_user_file(str(token),SCOPES) if token.is_file() else None
    if credentials and credentials.expired and credentials.refresh_token:credentials.refresh(Request())
    if not credentials or not credentials.valid:
        if action!='authorize':raise SystemExit('Calendar authorization is required.')
        flow=InstalledAppFlow.from_client_secrets_file(str(client),SCOPES)
        # Only after the user has approved this specific Calendar permission.
        credentials=flow.run_local_server(host='127.0.0.1',port=8765,open_browser=False,timeout_seconds=300)
    token.parent.mkdir(parents=True,exist_ok=True);token.write_text(credentials.to_json(),encoding='utf-8')
    service=build('calendar','v3',credentials=credentials,cache_discovery=False)
    calendar=e.get('GOOGLE_CALENDAR_ID')
    if not calendar:
        if action!='authorize':raise SystemExit('The application test calendar is not created yet.')
        result=service.calendars().insert(body={'summary':'DealPilot Development','description':'Synthetic development bookings only.','timeZone':'Asia/Kolkata'}).execute()
        calendar=result['id'];save_value('GOOGLE_CALENDAR_ID',calendar)
    result=service.calendars().get(calendarId=calendar).execute()
    events=service.events().list(calendarId=calendar,maxResults=1).execute()
    print(json.dumps({'calendar_authorized':True,'calendar_name':result.get('summary'),'time_zone':result.get('timeZone'),'event_read_verified':True,'permission':'calendar.app.created','personal_calendar_access_requested':False}))

if __name__=='__main__':main()
