import numpy as np
import matplotlib.pyplot as plt
from analysis.pyCircFit_main import circlefit, S21_hanger

def circle_fit(freq,re,im,power,plotResults=True):

    cresults = circlefit(freq/1e6, re, im, fittype='hanger', plotlabel='test', plot_detail = False, print_results=False, show_plots=False, fitQscl=1, fano = True)
    fit_data = S21_hanger(cresults['a'], cresults['alpha'], 0, cresults['fr'], 
                            cresults['Qtot'], cresults['Qc'], cresults['phi'], freq/1e6)
    h = 6.63*1e-34
    q = np.abs(cresults['Qtot'])
    q_err = cresults['Qtot_stderr']
    qc = cresults['Qc']
    qc_err = np.abs(cresults['Qc_stderr'])
    qi = cresults['Qi']
    qi_err = np.abs(cresults['Qi_stderr'])
    f = cresults['fr']*1e6
    f_err = cresults['fr_stderr']
    p = (10**((power)/10))*1e-3
    n= 0.1*p*q**2/qc/(h*f**2*np.pi)
    a = cresults['a']

    # plotting results 
    if (plotResults):
        ## from Kaushal's code to plot circle fit
        plt.figure(figsize=(14,14))
        plt.scatter(re, im, label= 'IQ data', s=10)
        plt.plot(np.real(fit_data), np.imag(fit_data), label='IQ fit', linewidth=6, color='C2')
        plt.legend(fontsize=28, loc='upper right')
        plt.xticks(fontsize=24)
        plt.yticks(fontsize=24)
        plt.xlabel('I (a.u.)', fontsize=24)
        plt.ylabel('Q (a.u.)', fontsize=24)
        plt.suptitle(f'Resonator: {power} dBm ' + r'$\langle n_{i}\rangle = $' + f'{np.round(n, 2)}', fontsize=42)
        plt.gca().set_aspect('equal')
        plt.show()

    return q,q_err,qc,qc_err,qi,qi_err,f,f_err,p,n,a