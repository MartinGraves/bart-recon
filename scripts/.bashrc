# Sample .bashrc for SuSE Linux
# Copyright (c) SuSE GmbH Nuernberg

# There are 3 different types of shells in bash: the login shell, normal shell
# and interactive shell. Login shells read ~/.profile and interactive shells
# read ~/.bashrc; in our setup, /etc/profile sources ~/.bashrc - thus all
# settings made here will also take effect in a login shell.
#
# NOTE: It is recommended to make language settings in ~/.profile rather than
# here, since multilingual X sessions would not work properly if LANG is over-
# ridden in every subshell.

# Some applications read the EDITOR variable to determine your favourite text
# editor. So uncomment the line below and enter the editor of your choice :-)
#export EDITOR=/usr/bin/vim
#export EDITOR=/usr/bin/mcedit

# For some news readers it makes sense to specify the NEWSSERVER variable here
#export NEWSSERVER=your.news.server

# If you want to use a Palm device with Linux, uncomment the two lines below.
# For some (older) Palm Pilots, you might need to set a lower baud rate
# e.g. 57600 or 38400; lowest is 9600 (very slow!)
#

#export PILOTPORT=/dev/pilot
#export PILOTRATE=115200

cat >> ~/.bashrc <<'EOF'

# --- Start ssh-agent automatically (WSL) ---
if [ -z "$SSH_AUTH_SOCK" ] || ! ssh-add -l >/dev/null 2>&1; then
  eval "$(ssh-agent -s)" >/dev/null
fi
EOF


test -s ~/.alias && . ~/.alias || true
export DISPLAY=`ip route list default | awk '{print $3}'`:0.0
export PATH=$PATH:/mnt/c/Users/gravesm/AppData/Local/Programs/Microsoft\ VS\ Code/bin
echo $DISPLAY

if ! pgrep ssh-agent > /dev/null; then
  eval "$(ssh-agent -s)" >/dev/null
fi
export SDKTOP=/opt/orchestra/orchestra-sdk-libs_3.0.3
export HDF5_ROOT=$SDKTOP/3p
export ISMRMRD_HOME=$HOME/local/ismrmrd
export GE_TOOLS_HOME=$HOME/local/ge-tools
export PATH=$GE_TOOLS/bin:$PATH
export PATH=$ISMRMRD_HOME/bin:$GE_TOOLS_HOME/bin:$PATH
export LD_LIBRARY_PATH=$ISMRMRD_HOME/lib64:$GE_TOOLS_HOME/lib:$SDKTOP/lib:$SDKTOP/3p/lib:$LD_LIBRARY_PATH
export PATH=/opt/cmake/bin:$PATH
export PATH=$HOME/local/bart:$PATH


	#--------------------------------------------------
	# Start of ESE environment setup for release MR29.1_R01 .
	#--------------------------------------------------

alias ese2MR29.1_R01='source /ESE_MR29.1_R01/psd/bin/set_ese_vars_bash'
#ese2MR29.1_R01

	#--------------------------------------------------
	# End of ESE environment setup for release MR29.1_R01 .
	#--------------------------------------------------


#export DISPLAY=`ip route list default | awk '{print $3}'`:0.0


	#--------------------------------------------------
	# Start of ESE environment setup for release MR30.0_R01 .
	#--------------------------------------------------

alias ese2MR30.0_R01='source /ESE_MR30.0_R01/psd/bin/set_ese_vars_bash'
#ese2MR30.0_R01

	#--------------------------------------------------
	# End of ESE environment setup for release MR30.0_R01 .
	#--------------------------------------------------




	#--------------------------------------------------
	# Start of ESE environment setup for release MR30.1_R01 .
	#--------------------------------------------------

alias ese2MR30.1_R01='source /ESE_MR30.1_R01/psd/bin/set_ese_vars_bash'
ese2MR30.1_R01

	#--------------------------------------------------
	# End of ESE environment setup for release MR30.1_R01 .
	#--------------------------------------------------




	#--------------------------------------------------
	# Start of ESE environment setup for release MP26.0_R02 .
	#--------------------------------------------------

alias ese2MP26.0_R02='source /ESE_MP26.0_R02/psd/config/set_ese_vars_bash'
ese2MP26.0_R02

	#--------------------------------------------------
	# End of ESE environment setup for release MP26.0_R02 .
	#--------------------------------------------------


export PATH="$HOME/.local/bin:$PATH"

# >>> conda initialize >>>
# !! Contents within this block are managed by 'conda init' !!
__conda_setup="$('/home/mjg40/miniconda3/bin/conda' 'shell.bash' 'hook' 2> /dev/null)"
if [ $? -eq 0 ]; then
    eval "$__conda_setup"
else
    if [ -f "/home/mjg40/miniconda3/etc/profile.d/conda.sh" ]; then
        . "/home/mjg40/miniconda3/etc/profile.d/conda.sh"
    else
        export PATH="/home/mjg40/miniconda3/bin:$PATH"
    fi
fi
unset __conda_setup
# <<< conda initialize <<<

export PATH="$HOME/bart:$PATH"
export PATH="$HOME/bart:$PATH"
export PYTHONPATH="$HOME/mri_env/python:$PYTHONPATH"

# --- Start ssh-agent automatically (WSL) ---
if [ -z "$SSH_AUTH_SOCK" ] || ! ssh-add -l >/dev/null 2>&1; then
  eval "$(ssh-agent -s)" >/dev/null
fi

# --- Start ssh-agent automatically (WSL) ---
if [ -z "$SSH_AUTH_SOCK" ] || ! ssh-add -l >/dev/null 2>&1; then
  eval "$(ssh-agent -s)" >/dev/null
fi

# --- Start ssh-agent automatically (WSL) ---
if [ -z "$SSH_AUTH_SOCK" ] || ! ssh-add -l >/dev/null 2>&1; then
  eval "$(ssh-agent -s)" >/dev/null
fi

# --- Start ssh-agent automatically (WSL) ---
if [ -z "$SSH_AUTH_SOCK" ] || ! ssh-add -l >/dev/null 2>&1; then
  eval "$(ssh-agent -s)" >/dev/null
fi

# --- Start ssh-agent automatically (WSL) ---
if [ -z "$SSH_AUTH_SOCK" ] || ! ssh-add -l >/dev/null 2>&1; then
  eval "$(ssh-agent -s)" >/dev/null
fi

# --- Start ssh-agent automatically (WSL) ---
if [ -z "$SSH_AUTH_SOCK" ] || ! ssh-add -l >/dev/null 2>&1; then
  eval "$(ssh-agent -s)" >/dev/null
fi

# --- Start ssh-agent automatically (WSL) ---
if [ -z "$SSH_AUTH_SOCK" ] || ! ssh-add -l >/dev/null 2>&1; then
  eval "$(ssh-agent -s)" >/dev/null
fi

# --- Start ssh-agent automatically (WSL) ---
if [ -z "$SSH_AUTH_SOCK" ] || ! ssh-add -l >/dev/null 2>&1; then
  eval "$(ssh-agent -s)" >/dev/null
fi

# --- Start ssh-agent automatically (WSL) ---
if [ -z "$SSH_AUTH_SOCK" ] || ! ssh-add -l >/dev/null 2>&1; then
  eval "$(ssh-agent -s)" >/dev/null
fi

# --- Start ssh-agent automatically (WSL) ---
if [ -z "$SSH_AUTH_SOCK" ] || ! ssh-add -l >/dev/null 2>&1; then
  eval "$(ssh-agent -s)" >/dev/null
fi

# --- Start ssh-agent automatically (WSL) ---
if [ -z "$SSH_AUTH_SOCK" ] || ! ssh-add -l >/dev/null 2>&1; then
  eval "$(ssh-agent -s)" >/dev/null
fi

# --- Start ssh-agent automatically (WSL) ---
if [ -z "$SSH_AUTH_SOCK" ] || ! ssh-add -l >/dev/null 2>&1; then
  eval "$(ssh-agent -s)" >/dev/null
fi
