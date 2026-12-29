#!/bin/sh
# Makes a certificate authority and a server certificate for this machine: tools/certs.sh DIRECTORY [DAYS]
# For trying things out. The key of the authority is thrown away, so it can never sign anything else.
set -eu
cd "$1"
days=${2:-7}
umask 077
openssl ecparam -name prime256v1 -genkey -noout -out ca-key.pem
openssl req -x509 -new -key ca-key.pem -sha256 -days "$days" -subj "/CN=sfandrei for trying out" \
    -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign" -out ca.pem
openssl ecparam -name prime256v1 -genkey -noout -out key.pem
printf 'subjectAltName=DNS:localhost,IP:127.0.0.1\nbasicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\n' > ext
openssl req -new -key key.pem -subj "/CN=localhost" | openssl x509 -req -in - -CA ca.pem -CAkey ca-key.pem -CAcreateserial -sha256 -days "$days" -extfile ext -out cert.pem 2>/dev/null
rm -f ca-key.pem ca.srl ext
chmod 644 ca.pem cert.pem
