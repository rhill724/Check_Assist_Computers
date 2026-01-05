# This script calls the Zoho Assist API to see if our Edgeserv machines are online
# If not it will email an alert
# Robert Hill
# for ESS
# 04/17/2023
# python v 3.8
#====================================================================================================================
# CHANGE LOG
# 4/26/23 changed to call api every 5 minutes, ping server public IP if offline, 
# write offline events to log, email when back online
# 4/27/23 added ping results to email
# 9/29/23 updated to work with the changes to the Assist API  also added check for status code on HTTP request


# get needed modules
import json
import requests
from datetime import datetime
import sys
import os
import smtplib
from pprint import pprint
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import time
import psutil
import platform    # For getting the operating system name
import subprocess  # For executing a shell command

# The following should only be used when compiling the executable
processName = 'checkAssistComputersUp.exe'
processCounter = 0
for p in psutil.process_iter(attrs=['name']):
   if processName in p.name():
       processCounter += 1
if processCounter > 2:
   sys.exit(1)
    
computerIdArray = []

    # setup our paths
PATH = os.path.expanduser('~')
programPath = PATH + '\zohoAssistMonitor'
if not os.path.exists(programPath):
    os.makedirs(programPath)
# INIFILE = r'\.ini'
# INIPATH = programPath + INIFILE
LOGFILE = r'\zoho_assist_mon.txt'

#Use this header for AUTH
HEADS = {'Authorization':'Zoho-oauthtoken ','x-com-zoho-assist-department-id':'<department ID>'}

# URL to get a current access token for the API
refreshURL= 'https://accounts.zoho.com/oauth/v2/token?refresh_token=<token>&client_id=<client id>&client_secret=<client secret>&scope=ZohoAssist.unattended.computer.READ&grant_type=refresh_token'

def convertEpochTime(eTime):
    t = eTime/1000
    return datetime.fromtimestamp(t).strftime('%m-%d-%Y %H:%M:%S')
    

def ping(host):
    """
    Returns True if host (str) responds to a ping request.
    Remember that a host may not respond to a ping (ICMP) request even if the host name is valid.
    """

    # Option for the number of packets as a function of
    param = '-n' if platform.system().lower()=='windows' else '-c'

    # Building the command. Ex: "ping -c 1 google.com"
    command = ['ping', param, '1', host]

    return subprocess.call(command) == 0
    
def emailAlert(compName, status, additionalInfo =''):
    text = 'email from ESS DEV'
    try:
        mail_content = '!! ALERT: The server for ' + compName + ' is ' + status + ' !! \n' + additionalInfo
        # The mail addresses and password
        smtp_user = <smtp user>
        smtp_pass = <smtp password>
        sender_address = <sender>
        receiver_addresses = [<recipient>]
        # Setup the MIME
        message = MIMEMultipart()
        message['From'] = sender_address
        message['To'] = ", ".join(receiver_addresses)
        message['Subject'] = 'EDGESERV SERVER ' + status   #The subject line
        # The body and the attachments for the mail
        message.attach(MIMEText(mail_content, 'plain'))
        # send email via essforpos
        session = smtplib.SMTP('smtp.ionos.com', 587)
        session.ehlo()
        session.starttls()
        session.ehlo()

        session.login(smtp_user, smtp_pass) #login with mail_id and password
        session.sendmail(sender_address, receiver_addresses, message.as_string())
        session.close()
        text = 'test email sent'
    except Exception as e:
        text = e
    finally:
        return(text)

def logEvent(data):
    # create/open our log FILE 
    try:
        log = open(programPath + LOGFILE,'a')
        dtNow = datetime.now()
        now = str(dtNow.strftime('%m-%d-%Y %H:%M:%S'))
        log.write(now + '\n')
        log.write(data + '\n')
        log.close()
    except OSError as err:
        #print("OS error: {0}".format(err))
        sys.exit(1)

def getToken():
    try:
        r=requests.post(refreshURL)
        data=r.json()
        accessToken=str(data['access_token'])
        return accessToken
    except OSError as err:
        #print("OS error: {0}".format(err))
        logEvent("OS error: {0}".format(err))

def getUnattendedComputers():
    unattendedComputers = 'https://assist.zoho.com/api/v2/devices'
    #EOF = False                    # This could need implemented in the future if there are too many computers
    payload = {'group_ids':<group id>}
    try:
        r = requests.get(unattendedComputers, params=payload, headers=HEADS)     
        computerData = r.json()
        if r.status_code != 200:
            logEvent('Request Failed: \n' + computerData)
            return none
        return computerData
    except OSError as err:
        #print("OS error: {0}".format(err))
        logEvent("OS error: {0}".format(err))
        
def parseData(compData):
    try:
        x = compData['representation']
        for computer in x['computers']:
            computerID = computer['urs_key']
            name = computer['display_name']
            compStatus = computer['device_info']['status']
            if compStatus == 'offline' and computerID not in computerIdArray:
                ip = computer['device_info']['public_ip_address']
                pinged = ping(ip)
                emailAlert(name, 'offline','Ping returned ' + str(pinged) )
                logEvent(name + ' is offline.  Ping returned ' + str(pinged))
                computerIdArray.append(computerID)
            elif compStatus == 'online' and computerID in computerIdArray:
                computerIdArray.remove(computerID)
                logEvent(name + ' is back online ')
                emailAlert(name, 'back online')
    except OSError as err:
        logEvent("OS error: {0}".format(err))
        
                   
logEvent('START PROGRAM: ************')              
# use refresh token to get accessToken
i=4
while True:
    try:
        if i > 3:
            newToken = getToken()
            i = 1
        else:
            i += 1
        if len(newToken) > 0:
            HEADS['Authorization'] = 'Zoho-oauthtoken ' + newToken
            # start getting tickets
            compData = getUnattendedComputers()
            if compData is not None:
                parseData(compData)
        
        time.sleep(900)
    except OSError as err:
        logEvent("OS error: {0}".format(err))
