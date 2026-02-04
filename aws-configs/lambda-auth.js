'use strict';

const fs = require('fs');
const path = require('path');

function loadEnvCredentials() {
    if (!process.env.BASIC_AUTH_USER || !process.env.BASIC_AUTH_PASSWORD) {
        const candidatePaths = [
            path.resolve(__dirname, '.env'),
            path.resolve(__dirname, '..', '.env')
        ];

        for (const envPath of candidatePaths) {
            if (!fs.existsSync(envPath)) {
                continue;
            }

            const fileContents = fs.readFileSync(envPath, 'utf8');
            fileContents.split(/\r?\n/).forEach((line) => {
                const trimmed = line.trim();
                if (!trimmed || trimmed.startsWith('#')) {
                    return;
                }
                const [key, ...rest] = trimmed.split('=');
                if (!key) {
                    return;
                }
                const value = rest.join('=').trim();
                if (value && typeof process.env[key] === 'undefined') {
                    process.env[key] = value;
                }
            });
            break;
        }
    }

    const username = process.env.BASIC_AUTH_USER;
    const password = process.env.BASIC_AUTH_PASSWORD;

    if (!username || !password) {
        throw new Error('Missing BASIC_AUTH_USER or BASIC_AUTH_PASSWORD environment variables');
    }

    return { username, password };
}

const { username: authUser, password: authPass } = loadEnvCredentials();

/**
 * Lambda@Edge function for Basic Authentication
 * 
 * This function intercepts viewer requests to CloudFront and requires
 * Basic HTTP Authentication before allowing access to the IGV-Web application.
 * 
 * Deploy this function to Lambda in us-east-1 region and associate it with
 * your CloudFront distribution as a viewer-request trigger.
 */

exports.handler = (event, context, callback) => {
    // Get request and request headers
    const request = event.Records[0].cf.request;
    const headers = request.headers;

    // For better security, use AWS Secrets Manager:
    // const AWS = require('aws-sdk');
    // const secretsManager = new AWS.SecretsManager({region: 'us-east-1'});
    // const secret = await secretsManager.getSecretValue({SecretId: 'igv-web-auth'}).promise();
    // const credentials = JSON.parse(secret.SecretString);
    // const authUser = credentials.username;
    // const authPass = credentials.password;
    
    // Construct the Basic Auth string
    const authString = 'Basic ' + Buffer.from(authUser + ':' + authPass).toString('base64');

    // Check if Authorization header exists and matches
    if (typeof headers.authorization === 'undefined' || 
        headers.authorization[0].value !== authString) {
        
        // Return 401 Unauthorized response with authentication prompt
        const response = {
            status: '401',
            statusDescription: 'Unauthorized',
            body: 'Authentication required',
            headers: {
                'www-authenticate': [{
                    key: 'WWW-Authenticate',
                    value: 'Basic realm="IGV Web Application - Protected Access"'
                }],
                'content-type': [{
                    key: 'Content-Type',
                    value: 'text/plain'
                }]
            },
        };
        callback(null, response);
        return;
    }

    // Authentication successful - continue with the request
    callback(null, request);
};
